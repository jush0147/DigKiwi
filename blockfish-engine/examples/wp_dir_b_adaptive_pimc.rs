//! Neon Direction B (Post-Seventh Independent Review §8-B):
//! Cost-Aware Adaptive PIMC (World-Major Racing) Verification & Closed-Loop Full-100L Benchmark.
//!
//! Supports deterministic move-log checkpoint/resume (`--chunk-turns N`) so full 100L games
//! never hit shell timeouts while remaining 100% bit-identical to uninterrupted runs.
//!
//! Subcommands:
//!   1. `--verify-world-major <seed> <raw_jsonl_out> <ckpt_file> <chunk_turns>`
//!      Compares original Root-Major `L0_Formal` vs World-Major (`racing_mode=0`) on every turn
//!      of a full 100L Official Jstris game (`Config::jstris_100l(Some(seed))`, `jstris_first_bag=true`).
//!      Appends raw per-turn JSONL and prints DONE or CONTINUE.
//!
//!   2. `--closed-loop <arm> <seed_start> <count> <csv_out> <ckpt_dir> <chunk_turns>`
//!      Arms: `Uniform_16`, `Uniform_8`, `Uniform_6`, `Racing_CRN_M`, `Racing_CRN_SE`
//!      Plays `<count>` full 100L Official Jstris games in parallel across 2 threads with exact
//!      `CLOCK_THREAD_CPUTIME_ID` accounting, zero trace overhead, and safe-stop (`n+r>161`) logging.

use block_stacker::{Config as BSConfig, Ruleset, Stacker};
use blockfish::{
    ai::{BagTracker, BeamConfig, FastAI, GameContext, PimcRootTrace, SpatialValueModel},
    Input, StackerExt as _,
};
use std::fs::{File, OpenOptions};
use std::io::{BufRead, BufReader, BufWriter, Write};
use std::path::Path;
use std::sync::{Arc, Mutex};
use std::time::Instant;

const BC4_PATH: &str = "models/spatial_bc4.txt";

#[repr(C)]
struct Timespec {
    tv_sec: i64,
    tv_nsec: i64,
}

#[repr(C)]
struct Rusage {
    ru_utime: Timespec,
    ru_stime: Timespec,
    ru_maxrss: i64,
    ru_ixrss: i64,
    ru_idrss: i64,
    ru_isrss: i64,
    ru_minflt: i64,
    ru_majflt: i64,
    ru_nswap: i64,
    ru_inblock: i64,
    ru_oublock: i64,
    ru_msgsnd: i64,
    ru_msgrcv: i64,
    ru_nsignals: i64,
    ru_nvcsw: i64,
    ru_nivcsw: i64,
}

extern "C" {
    fn clock_gettime(clk_id: i32, tp: *mut Timespec) -> i32;
    fn getrusage(who: i32, usage: *mut Rusage) -> i32;
}

#[inline]
fn thread_cpu_us() -> u64 {
    let mut ts = Timespec { tv_sec: 0, tv_nsec: 0 };
    unsafe {
        if clock_gettime(3, &mut ts as *mut Timespec) == 0 {
            (ts.tv_sec as u64) * 1_000_000 + (ts.tv_nsec as u64) / 1_000
        } else {
            0
        }
    }
}

fn peak_rss_kib() -> u64 {
    let mut ru: Rusage = unsafe { std::mem::zeroed() };
    unsafe {
        if getrusage(0, &mut ru as *mut Rusage) == 0 && ru.ru_maxrss > 0 {
            ru.ru_maxrss as u64
        } else {
            0
        }
    }
}

fn build_l0_formal_cfg(sm: Arc<SpatialValueModel>) -> BeamConfig {
    let mut cfg = BeamConfig::default();
    cfg.beam_width = 80;
    cfg.max_per_root = 16;
    cfg.rollout_top_k = 0;
    cfg.rollout_horizon = 0;
    cfg.rollout_samples = 0;
    cfg.rerank_roots = 0;
    cfg.pimc_worlds = 0;
    cfg.pimc_horizon = 0;
    cfg.root_pimc_prescreen_worlds = 0;
    cfg.root_pimc_worlds = 16;
    cfg.root_pimc_horizon = 10;
    cfg.root_pimc_roots = 32;
    cfg.root_pimc_fine_roots = 10;
    cfg.root_pimc_width = 36;
    cfg.root_pimc_margin = 500;
    cfg.root_pimc_weight_pct = 100;
    cfg.bag_det_extend = true;
    cfg.fog_spawn = false;
    cfg.endgame_solver = true;
    cfg.endgame_wide = true;
    cfg.simulate_cheese_spawn = true;
    cfg.spatial_model = Some(sm);
    cfg.exact_mlp_bound = true;
    cfg.jstris_official_rules = true;
    cfg.no_hallucinated_goal = true;
    cfg.root_pimc_cvar_pct = 25;
    cfg
}

fn build_arm_cfg(arm: &str, sm: Arc<SpatialValueModel>) -> BeamConfig {
    let mut cfg = build_l0_formal_cfg(sm);
    match arm {
        "Uniform_16" => {
            cfg.root_pimc_worlds = 16;
            cfg.root_pimc_world_major = false;
            cfg.root_pimc_racing_mode = 0;
        }
        "Uniform_8" => {
            cfg.root_pimc_worlds = 8;
            cfg.root_pimc_world_major = false;
            cfg.root_pimc_racing_mode = 0;
        }
        "Uniform_6" => {
            cfg.root_pimc_worlds = 6;
            cfg.root_pimc_world_major = false;
            cfg.root_pimc_racing_mode = 0;
        }
        "Racing_CRN_M" => {
            cfg.root_pimc_worlds = 16;
            cfg.root_pimc_world_major = true;
            cfg.root_pimc_racing_mode = 1;
            cfg.root_pimc_racing_w1 = 4;
            cfg.root_pimc_racing_w2 = 8;
            cfg.root_pimc_racing_p1 = 120;
            cfg.root_pimc_racing_p2 = 60;
        }
        "Racing_CRN_SE" => {
            cfg.root_pimc_worlds = 16;
            cfg.root_pimc_world_major = true;
            cfg.root_pimc_racing_mode = 2;
            cfg.root_pimc_racing_w1 = 4;
            cfg.root_pimc_racing_w2 = 8;
            cfg.root_pimc_racing_p1 = 150;
            cfg.root_pimc_racing_p2 = 120;
        }
        other => panic!("Unknown arm: {}", other),
    }
    cfg
}

fn fmt_inputs(inputs: &[Input]) -> String {
    let mut s = String::new();
    for (i, inp) in inputs.iter().enumerate() {
        if i > 0 {
            s.push(',');
        }
        s.push_str(&format!("{:?}", inp));
    }
    s
}

fn parse_inputs(s: &str) -> Vec<Input> {
    if s.trim().is_empty() {
        return Vec::new();
    }
    s.trim()
        .split(',')
        .map(|tok| match tok.trim() {
            "Left" => Input::Left,
            "Right" => Input::Right,
            "CW" => Input::CW,
            "CCW" => Input::CCW,
            "Rot180" => Input::Rot180,
            "SD" => Input::SD,
            "HD" => Input::HD,
            "Hold" => Input::Hold,
            other => panic!("Unknown input token: {}", other),
        })
        .collect()
}

#[derive(Default)]
struct GameCkpt {
    done: bool,
    pimc_turns: usize,
    s1_nodes: usize,
    pimc_nodes: usize,
    w_evals: usize,
    w_max: usize,
    cpu_us: u64,
    wall_us: u64,
    safe_stop_turn: Option<usize>,
    safe_stop_cpu_us: Option<u64>,
    // For verify mode
    mm_move: usize,
    mm_inputs: usize,
    mm_rating: usize,
    mm_nodes: usize,
    mm_branch: usize,
    mm_trace: usize,
    stale_hook: usize,
    moves: Vec<Vec<Input>>,
}

fn load_ckpt(path: &str) -> GameCkpt {
    let mut ck = GameCkpt::default();
    if !Path::new(path).exists() {
        return ck;
    }
    let f = File::open(path).expect("open ckpt");
    let rdr = BufReader::new(f);
    for (li, line) in rdr.lines().enumerate() {
        let line = line.unwrap();
        if li == 0 {
            let parts: Vec<&str> = line.trim().split(',').collect();
            if parts.len() >= 17 {
                ck.done = parts[0] == "1";
                ck.pimc_turns = parts[1].parse().unwrap_or(0);
                ck.s1_nodes = parts[2].parse().unwrap_or(0);
                ck.pimc_nodes = parts[3].parse().unwrap_or(0);
                ck.w_evals = parts[4].parse().unwrap_or(0);
                ck.w_max = parts[5].parse().unwrap_or(0);
                ck.cpu_us = parts[6].parse().unwrap_or(0);
                ck.wall_us = parts[7].parse().unwrap_or(0);
                ck.safe_stop_turn = if parts[8] == "-" { None } else { parts[8].parse().ok() };
                ck.safe_stop_cpu_us = if parts[9] == "-" { None } else { parts[9].parse().ok() };
                ck.mm_move = parts[10].parse().unwrap_or(0);
                ck.mm_inputs = parts[11].parse().unwrap_or(0);
                ck.mm_rating = parts[12].parse().unwrap_or(0);
                ck.mm_nodes = parts[13].parse().unwrap_or(0);
                ck.mm_branch = parts[14].parse().unwrap_or(0);
                ck.mm_trace = parts[15].parse().unwrap_or(0);
                ck.stale_hook = parts[16].parse().unwrap_or(0);
            }
        } else if !line.trim().is_empty() {
            ck.moves.push(parse_inputs(&line));
        }
    }
    ck
}

fn save_ckpt(path: &str, ck: &GameCkpt) {
    if let Some(parent) = Path::new(path).parent() {
        std::fs::create_dir_all(parent).ok();
    }
    let tmp = format!("{}.tmp", path);
    {
        let mut w = BufWriter::new(File::create(&tmp).expect("create ckpt tmp"));
        let sst = ck.safe_stop_turn.map_or("-".to_string(), |v| v.to_string());
        let ssc = ck.safe_stop_cpu_us.map_or("-".to_string(), |v| v.to_string());
        writeln!(
            w,
            "{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{}",
            if ck.done { 1 } else { 0 },
            ck.pimc_turns,
            ck.s1_nodes,
            ck.pimc_nodes,
            ck.w_evals,
            ck.w_max,
            ck.cpu_us,
            ck.wall_us,
            sst,
            ssc,
            ck.mm_move,
            ck.mm_inputs,
            ck.mm_rating,
            ck.mm_nodes,
            ck.mm_branch,
            ck.mm_trace,
            ck.stale_hook,
        )
        .unwrap();
        for mv in &ck.moves {
            writeln!(w, "{}", fmt_inputs(mv)).unwrap();
        }
        w.flush().unwrap();
    }
    std::fs::rename(&tmp, path).expect("rename ckpt");
}

fn write_trace_jsonl_line(
    w: &mut BufWriter<File>,
    seed: u64,
    turn: usize,
    rem_g: u16,
    g_rows: u16,
    branch: &str,
    s1_nodes: usize,
    pimc_nodes: usize,
    chosen_piece: char,
    chosen_i: i16,
    chosen_j: i16,
    chosen_rot: u8,
    chosen_hold: bool,
    chosen_rating: i64,
    chosen_inputs: &[Input],
    trace: &[PimcRootTrace],
) {
    let mut line = format!(
        "{{\"seed\":{},\"turn\":{},\"rem_g\":{},\"g_rows\":{},\"branch\":\"{}\",\"s1_nodes\":{},\"pimc_nodes\":{},\"chosen\":{{\"piece\":\"{}\",\"i\":{},\"j\":{},\"rot\":{},\"hold\":{},\"rating\":{},\"inputs\":\"{}\"}},\"roots\":[",
        seed,
        turn,
        rem_g,
        g_rows,
        branch,
        s1_nodes,
        pimc_nodes,
        chosen_piece,
        chosen_i,
        chosen_j,
        chosen_rot,
        chosen_hold,
        chosen_rating,
        fmt_inputs(chosen_inputs)
    );
    for (ri, r) in trace.iter().enumerate() {
        if ri > 0 {
            line.push(',');
        }
        let wc = r.w_eval_cnt;
        line.push_str(&format!(
            "{{\"root_idx\":{},\"piece\":\"{}\",\"i\":{},\"j\":{},\"rot\":{},\"hold\":{},\"s1_sc\":{},\"agg_sc\":{},\"w_eval_cnt\":{},\"w_scores\":{:?},\"w_nodes\":{:?},\"w_cpu_us\":{:?}}}",
            r.root_idx,
            r.piece,
            r.norm_i,
            r.norm_j,
            r.orient,
            r.did_hold,
            r.s1_sc,
            r.agg_sc,
            wc,
            &r.w_scores[..wc],
            &r.w_nodes[..wc],
            &r.w_cpu_us[..wc],
        ));
    }
    line.push_str("]}\n");
    w.write_all(line.as_bytes()).unwrap();
    w.flush().unwrap();
}

/// Question 1: Bit-identical equivalence check (`Root-Major` vs `World-Major racing=0`)
/// running both engines in parallel on 2 cores per turn, with checkpoint/resume.
fn run_verify_world_major(
    seed: u64,
    raw_jsonl_out: &str,
    ckpt_file: &str,
    chunk_turns: usize,
    sm: Arc<SpatialValueModel>,
) {
    let mut ck = load_ckpt(ckpt_file);
    if ck.done {
        println!("VERIFY_STATUS=DONE seed={} pieces={} mm_move={} mm_inputs={} mm_rating={} mm_nodes={} mm_branch={} mm_trace={} stale_hook={}",
            seed, ck.moves.len(), ck.mm_move, ck.mm_inputs, ck.mm_rating, ck.mm_nodes, ck.mm_branch, ck.mm_trace, ck.stale_hook);
        return;
    }

    let mut cfg_orig = build_l0_formal_cfg(Arc::clone(&sm));
    cfg_orig.root_pimc_world_major = false;
    cfg_orig.root_pimc_racing_mode = 0;
    cfg_orig.root_pimc_record_trace = true;

    let mut cfg_wm = build_l0_formal_cfg(Arc::clone(&sm));
    cfg_wm.root_pimc_world_major = true;
    cfg_wm.root_pimc_racing_mode = 0;
    cfg_wm.root_pimc_record_trace = true;

    let mut ai_orig = FastAI::new(cfg_orig);
    let mut ai_wm = FastAI::new(cfg_wm);

    let mut st = Stacker::new(Ruleset::jstris_180().into(), BSConfig::jstris_100l(Some(seed)));
    let mut tracker = BagTracker::new();
    let mut ds_tot = 0usize;
    let mut pcs = 0usize;

    // Fast deterministic replay of previously checkpointed moves (< 1 ms)
    for mv_full in &ck.moves {
        let snap = st.snapshot().expect("replay snap");
        let _ = tracker.observe(snap.hold, &snap.queue);
        let mut mv = mv_full.clone();
        assert_eq!(mv.pop(), Some(Input::HD));
        st.run(mv);
        let (_, ds) = st.hard_drop();
        pcs += 1;
        ds_tot += ds;
    }

    if let Some(parent) = Path::new(raw_jsonl_out).parent() {
        std::fs::create_dir_all(parent).ok();
    }
    let out_file = if pcs == 0 {
        File::create(raw_jsonl_out).expect("create raw_jsonl_out")
    } else {
        OpenOptions::new().create(true).append(true).open(raw_jsonl_out).expect("append raw_jsonl_out")
    };
    let mut out = BufWriter::new(out_file);

    let mut turns_this_chunk = 0usize;
    let t_wall = Instant::now();

    while ds_tot < 100
        && pcs < 400
        && turns_this_chunk < chunk_turns
        && st.current_piece_type().is_some()
        && !st.is_top_out()
    {
        let rem_g = 100usize.saturating_sub(ds_tot) as u16;
        let snap = match st.snapshot() {
            Some(x) => x,
            None => break,
        };
        let bm = tracker.observe(snap.hold, &snap.queue);
        let g_vis = st.garbage_rows() as u16;
        let ctx = GameContext {
            garbage_rows: Some(g_vis),
            remaining_garbage: Some(rem_g),
            next_bag_mask: Some(bm),
        };

        // Run both engines in parallel on 2 cores for the exact same (snap, ctx)
        let (res_orig_opt, res_wm_opt, cpu_o_us, cpu_w_us) = std::thread::scope(|s| {
            let snap_ref = &snap;
            let ai_o_ref = &mut ai_orig;
            let ai_w_ref = &mut ai_wm;
            let h1 = s.spawn(move || {
                let c0 = thread_cpu_us();
                let r = ai_o_ref.search_with_ctx(snap_ref, ctx);
                (r, thread_cpu_us().saturating_sub(c0))
            });
            let h2 = s.spawn(move || {
                let c0 = thread_cpu_us();
                let r = ai_w_ref.search_with_ctx(snap_ref, ctx);
                (r, thread_cpu_us().saturating_sub(c0))
            });
            let (r1, c1) = h1.join().unwrap();
            let (r2, c2) = h2.join().unwrap();
            (r1, r2, c1, c2)
        });
        ck.cpu_us += cpu_o_us + cpu_w_us;

        let res_orig = match res_orig_opt {
            Some(r) => r,
            None => break,
        };
        let res_wm = match res_wm_opt {
            Some(r) => r,
            None => {
                ck.mm_move += 1;
                break;
            }
        };

        let (br_o, s1_o, pimc_o) = ai_orig.last_search_stats();
        let (br_w, s1_w, pimc_w) = ai_wm.last_search_stats();
        let tr_o = ai_orig.last_pimc_trace();
        let tr_w = ai_wm.last_pimc_trace();

        if br_o != "s1_plus_pimc" && (!tr_o.is_empty() || !ai_orig.last_pimc_world_scores().is_empty()) {
            ck.stale_hook += 1;
        }
        if br_w != "s1_plus_pimc" && (!tr_w.is_empty() || !ai_wm.last_pimc_world_scores().is_empty()) {
            ck.stale_hook += 1;
        }

        let same_move = res_orig.best_place.color_idx == res_wm.best_place.color_idx
            && res_orig.best_place.norm_i == res_wm.best_place.norm_i
            && res_orig.best_place.norm_j == res_wm.best_place.norm_j
            && res_orig.best_place.tf.2 == res_wm.best_place.tf.2
            && res_orig.best_place.did_hold == res_wm.best_place.did_hold;
        if !same_move {
            ck.mm_move += 1;
        }
        if res_orig.inputs != res_wm.inputs {
            ck.mm_inputs += 1;
        }
        if res_orig.rating != res_wm.rating {
            ck.mm_rating += 1;
        }
        if res_orig.nodes_evaluated != res_wm.nodes_evaluated || s1_o != s1_w || pimc_o != pimc_w {
            ck.mm_nodes += 1;
        }
        if br_o != br_w {
            ck.mm_branch += 1;
        }
        let mut trace_ok = tr_o.len() == tr_w.len();
        if trace_ok {
            for (a, b) in tr_o.iter().zip(tr_w.iter()) {
                if a.root_idx != b.root_idx
                    || a.s1_sc != b.s1_sc
                    || a.agg_sc != b.agg_sc
                    || a.w_eval_cnt != b.w_eval_cnt
                    || a.w_scores[..a.w_eval_cnt] != b.w_scores[..b.w_eval_cnt]
                    || a.w_nodes[..a.w_eval_cnt] != b.w_nodes[..b.w_eval_cnt]
                {
                    trace_ok = false;
                    break;
                }
            }
        }
        if !trace_ok {
            ck.mm_trace += 1;
        }

        let chosen_piece = blockfish::ai::fast::idx_to_color(res_orig.best_place.color_idx as usize).as_char();
        write_trace_jsonl_line(
            &mut out,
            seed,
            pcs,
            rem_g,
            g_vis,
            br_o,
            s1_o,
            pimc_o,
            chosen_piece,
            res_orig.best_place.norm_i,
            res_orig.best_place.norm_j,
            res_orig.best_place.tf.2 as u8,
            res_orig.best_place.did_hold,
            res_orig.rating,
            &res_orig.inputs,
            tr_o,
        );
        if br_o == "s1_plus_pimc" {
            ck.pimc_turns += 1;
        }
        ck.s1_nodes += s1_o;
        ck.pimc_nodes += pimc_o;

        let mut mv = res_orig.inputs.clone();
        if mv.pop() != Some(Input::HD) {
            break;
        }
        ck.moves.push(res_orig.inputs);
        st.run(mv);
        let (_, ds) = st.hard_drop();
        pcs += 1;
        ds_tot += ds;
        turns_this_chunk += 1;
    }

    ck.wall_us += t_wall.elapsed().as_micros() as u64;
    let finished = ds_tot >= 100 || pcs >= 400 || st.current_piece_type().is_none() || st.is_top_out();
    ck.done = finished;
    save_ckpt(ckpt_file, &ck);

    println!(
        "VERIFY_STATUS={} seed={} pcs={} ds={} pimc_turns={} cpu_2eng_s={:.2} wall_s={:.2} mm_move={} mm_inputs={} mm_rating={} mm_nodes={} mm_branch={} mm_trace={} stale_hook={} rss_kib={}",
        if finished { "DONE" } else { "CONTINUE" },
        seed,
        pcs,
        ds_tot,
        ck.pimc_turns,
        (ck.cpu_us as f64) / 1e6,
        (ck.wall_us as f64) / 1e6,
        ck.mm_move,
        ck.mm_inputs,
        ck.mm_rating,
        ck.mm_nodes,
        ck.mm_branch,
        ck.mm_trace,
        ck.stale_hook,
        peak_rss_kib()
    );
}

/// Question 2: Closed-loop full 100L benchmark with checkpoint/resume across 2 threads.
fn run_closed_loop(
    arm: &str,
    seed_start: u64,
    count: usize,
    csv_out: &str,
    ckpt_dir: &str,
    chunk_turns: usize,
    sm: Arc<SpatialValueModel>,
) {
    let seeds: Vec<u64> = (0..count).map(|i| seed_start + i as u64).collect();
    if let Some(parent) = Path::new(csv_out).parent() {
        std::fs::create_dir_all(parent).ok();
    }
    std::fs::create_dir_all(ckpt_dir).ok();
    let need_header = !Path::new(csv_out).exists()
        || std::fs::metadata(csv_out).map_or(true, |m| m.len() == 0);
    let file = OpenOptions::new()
        .create(true)
        .append(true)
        .open(csv_out)
        .expect("open csv_out");
    let writer = Arc::new(Mutex::new(BufWriter::new(file)));
    if need_header {
        let mut w = writer.lock().unwrap();
        writeln!(
            w,
            "arm,seed,status,pieces,ds_cleared,turns,pimc_turns,s1_nodes,pimc_nodes,pimc_world_evals,pimc_max_world_evals,thread_cpu_s,wall_s,safe_stop_turn,safe_stop_cpu_s,peak_rss_kib"
        )
        .unwrap();
        w.flush().unwrap();
    }

    let avail_cpus = std::thread::available_parallelism().map(|n| n.get()).unwrap_or(2);
    let n_threads = avail_cpus.min(seeds.len().max(1));
    let chunk_sz = (seeds.len() + n_threads - 1) / n_threads;

    std::thread::scope(|s| {
        for chunk in seeds.chunks(chunk_sz.max(1)) {
            let sm_ref = Arc::clone(&sm);
            let w_ref = Arc::clone(&writer);
            s.spawn(move || {
                let mut ai = FastAI::new(build_arm_cfg(arm, sm_ref));
                for &seed in chunk {
                    let ck_path = format!("{}/{}_{}.ckpt", ckpt_dir, arm, seed);
                    let mut ck = load_ckpt(&ck_path);
                    if ck.done {
                        println!("CLOSED_LOOP_STATUS=ALREADY_DONE arm={} seed={} pcs={}", arm, seed, ck.moves.len());
                        continue;
                    }
                    let t_wall = Instant::now();
                    let mut st = Stacker::new(Ruleset::jstris_180().into(), BSConfig::jstris_100l(Some(seed)));
                    let mut tracker = BagTracker::new();
                    let mut ds_tot = 0usize;
                    let mut pcs = 0usize;

                    // Fast deterministic replay of previously checkpointed moves
                    for mv_full in &ck.moves {
                        let snap = st.snapshot().expect("replay snap");
                        let _ = tracker.observe(snap.hold, &snap.queue);
                        let mut mv = mv_full.clone();
                        assert_eq!(mv.pop(), Some(Input::HD));
                        st.run(mv);
                        let (_, ds) = st.hard_drop();
                        pcs += 1;
                        ds_tot += ds;
                    }

                    let t_cpu0 = thread_cpu_us();
                    let mut turns_this_chunk = 0usize;

                    while ds_tot < 100
                        && pcs < 400
                        && turns_this_chunk < chunk_turns
                        && st.current_piece_type().is_some()
                        && !st.is_top_out()
                    {
                        let rem_g = 100usize.saturating_sub(ds_tot) as u16;
                        if ck.safe_stop_turn.is_none() && pcs + (rem_g as usize) > 161 {
                            ck.safe_stop_turn = Some(pcs);
                            ck.safe_stop_cpu_us = Some(ck.cpu_us + thread_cpu_us().saturating_sub(t_cpu0));
                        }
                        let snap = match st.snapshot() {
                            Some(x) => x,
                            None => break,
                        };
                        let bm = tracker.observe(snap.hold, &snap.queue);
                        let g_vis = st.garbage_rows() as u16;
                        let ctx = GameContext {
                            garbage_rows: Some(g_vis),
                            remaining_garbage: Some(rem_g),
                            next_bag_mask: Some(bm),
                        };
                        let res = match ai.search_with_ctx(&snap, ctx) {
                            Some(r) => r,
                            None => break,
                        };
                        let (br, s1_n, pimc_n) = ai.last_search_stats();
                        let (we, wm) = ai.last_pimc_eval_counts();
                        ck.s1_nodes += s1_n;
                        ck.pimc_nodes += pimc_n;
                        if br == "s1_plus_pimc" {
                            ck.pimc_turns += 1;
                            ck.w_evals += we;
                            ck.w_max += wm;
                        }
                        let mut mv = res.inputs.clone();
                        if mv.pop() != Some(Input::HD) {
                            break;
                        }
                        ck.moves.push(res.inputs);
                        st.run(mv);
                        let (_, ds) = st.hard_drop();
                        pcs += 1;
                        ds_tot += ds;
                        turns_this_chunk += 1;
                    }

                    ck.cpu_us += thread_cpu_us().saturating_sub(t_cpu0);
                    ck.wall_us += t_wall.elapsed().as_micros() as u64;
                    let finished = ds_tot >= 100 || pcs >= 400 || st.current_piece_type().is_none() || st.is_top_out();
                    ck.done = finished;
                    save_ckpt(&ck_path, &ck);

                    if finished {
                        let cpu_s = (ck.cpu_us as f64) / 1e6;
                        let wall_s = (ck.wall_us as f64) / 1e6;
                        let status = if ds_tot >= 100 {
                            "CLEAR"
                        } else if st.is_top_out() {
                            "TOPOUT"
                        } else {
                            "STOPPED"
                        };
                        let ss_t = ck.safe_stop_turn.unwrap_or(pcs);
                        let ss_c = (ck.safe_stop_cpu_us.unwrap_or(ck.cpu_us) as f64) / 1e6;
                        let rss = peak_rss_kib();
                        let row = format!(
                            "{},{},{},{},{},{},{},{},{},{},{},{:.4},{:.4},{},{:.4},{}",
                            arm,
                            seed,
                            status,
                            pcs,
                            ds_tot,
                            pcs,
                            ck.pimc_turns,
                            ck.s1_nodes,
                            ck.pimc_nodes,
                            ck.w_evals,
                            ck.w_max,
                            cpu_s,
                            wall_s,
                            ss_t,
                            ss_c,
                            rss
                        );
                        println!("CLOSED_LOOP_DONE {}", row);
                        let mut w = w_ref.lock().unwrap();
                        writeln!(w, "{}", row).unwrap();
                        w.flush().unwrap();
                    } else {
                        println!(
                            "CLOSED_LOOP_CONTINUE arm={} seed={} pcs={} ds={} cpu_s={:.2}",
                            arm,
                            seed,
                            pcs,
                            ds_tot,
                            (ck.cpu_us as f64) / 1e6
                        );
                    }
                }
            });
        }
    });
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    if args.len() < 2 {
        eprintln!("Usage:");
        eprintln!("  {} --verify-world-major <seed> <raw_jsonl_out> <ckpt_file> <chunk_turns>", args[0]);
        eprintln!("  {} --closed-loop <arm> <seed_start> <count> <csv_out> <ckpt_dir> <chunk_turns>", args[0]);
        std::process::exit(1);
    }

    let mut sm = SpatialValueModel::load_from_file(BC4_PATH).expect("load BC-4");
    sm.prepare_fast();
    let sm_arc = Arc::new(sm);

    match args[1].as_str() {
        "--verify-world-major" => {
            let seed: u64 = args.get(2).and_then(|s| s.parse().ok()).unwrap_or(2026150000);
            let out = args.get(3).map(|s| s.as_str()).unwrap_or("research/dir_crn_bai/raw_matrix_verify.jsonl");
            let ckpt = args.get(4).map(|s| s.as_str()).unwrap_or("research/dir_crn_bai/ckpt/verify_2026150000.ckpt");
            let chunk: usize = args.get(5).and_then(|s| s.parse().ok()).unwrap_or(80);
            run_verify_world_major(seed, out, ckpt, chunk, sm_arc);
        }
        "--closed-loop" => {
            let arm = args.get(2).expect("missing <arm>");
            let seed_start: u64 = args.get(3).and_then(|s| s.parse().ok()).expect("missing <seed_start>");
            let count: usize = args.get(4).and_then(|s| s.parse().ok()).expect("missing <count>");
            let csv_out = args.get(5).expect("missing <csv_out>");
            let ckpt_dir = args.get(6).expect("missing <ckpt_dir>");
            let chunk: usize = args.get(7).and_then(|s| s.parse().ok()).unwrap_or(80);
            run_closed_loop(arm, seed_start, count, csv_out, ckpt_dir, chunk, sm_arc);
        }
        other => {
            eprintln!("Unknown mode: {}", other);
            std::process::exit(1);
        }
    }
}
