//! Neon P1 Shared 48-Source Natural-Entry Panel Generator (`digkiwi.p1.panel.v1`)
//!
//! Generates the SINGLE canonical 48-source natural-entry panel shared by Neon, Astra, and Sol:
//!   - Dev split (24 fresh unseen sources): `2026120001 ..= 2026120024`
//!   - Val split (24 fresh unseen sources): `2026121001 ..= 2026121024`
//!   - Strictly disjoint from all historical Neon / Astra / Sol seed ranges.
//!   - Pre-frozen 50/50 stratification (by source parity, zero cherry-picking):
//!       * Odd index  (12 dev + 12 val): first natural `true_endgame_finite` entry
//!         (`r_true == g_vis`, `g_vis ∈ {4,5,6}`, `hold.is_some()`, `cap_h <= 3`, `deadline` empty, `n < 260`)
//!       * Even index (12 dev + 12 val): first natural `midgame_continuous_refill` entry
//!         (`r_true > g_vis`, `g_vis ∈ {4,5,6}`, `hold.is_some()`, `cap_h <= 3`, `deadline` empty, `w_true >= 0`, `n < 260`)
//!   - Frozen deterministic roll-in policy: `BC-4` (`models/spatial_bc4.txt`) + `Beam-24`
//!     (`beam_width=24, max_per_root=8, root_pimc_worlds=0, simulate_cheese_spawn=true,
//!       bag_det_extend=true, exact_mlp_bound=true, jstris_official_rules=true, no_hallucinated_goal=true`).
//!   - Every captured entry records full §13.1 legal observables, exact 2-reveal conditional
//!     support (`support_2reveal` + equal-weight denominator derived purely from `bag_mask`),
//!     and exact replayable `prefix_inputs` verified on an independent `block_stacker::Stacker`.

use block_stacker::{Config as BSConfig, Ruleset, Stacker};
use blockfish::{
    ai::{
        fast::{color_to_idx, idx_to_color, FastBoard},
        BagTracker, BeamConfig, FastAI, GameContext, SpatialValueModel,
    },
    Input, StackerExt as _,
};
use serde::{Deserialize, Serialize};
use std::fs::File;
use std::io::{BufWriter, Write};
use std::sync::{Arc, Mutex};
use std::time::Instant;

const PANEL_SCHEMA: &str = "digkiwi.p1.panel.v1";
const BC4_PATH: &str = "models/spatial_bc4.txt";
const BC4_SHA256: &str = "d99ae1f07e629e95e115f30fb3e46fecee20eb3d14c5b9e2a94dc52da1238412";
const MAX_ROLLIN_PIECES: usize = 260;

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

#[inline]
fn piece_char(idx: u8) -> char {
    idx_to_color(idx as usize).as_char()
}

fn input_to_str(inp: Input) -> &'static str {
    match inp {
        Input::Left => "L",
        Input::Right => "R",
        Input::CW => "CW",
        Input::CCW => "CCW",
        Input::Rot180 => "180",
        Input::SD => "SD",
        Input::HD => "HD",
        Input::Hold => "HOLD",
    }
}

fn str_to_input(s: &str) -> Input {
    match s {
        "L" => Input::Left,
        "R" => Input::Right,
        "CW" => Input::CW,
        "CCW" => Input::CCW,
        "180" => Input::Rot180,
        "SD" => Input::SD,
        "HD" => Input::HD,
        "HOLD" => Input::Hold,
        other => panic!("unknown input {}", other),
    }
}

fn legal_obs_hash(
    board: &FastBoard,
    hold: Option<u8>,
    q6: &[u8],
    bag_mask: u8,
    g_vis: u16,
    rem_g: u16,
) -> u64 {
    let mut h: u64 = 0xcbf29ce484222325;
    let mix = |h: &mut u64, v: u64| {
        *h ^= v;
        *h = h.wrapping_mul(0x100000001b3);
    };
    mix(&mut h, board.rows as u64);
    mix(&mut h, board.garbage_rows as u64);
    for r in 0..(board.rows as usize) {
        mix(&mut h, (board.data[r] & 0x3FF) as u64);
    }
    mix(&mut h, hold.map_or(0xFFu64, |x| x as u64));
    for &p in q6 {
        mix(&mut h, p as u64);
    }
    mix(&mut h, bag_mask as u64);
    mix(&mut h, g_vis as u64);
    mix(&mut h, rem_g as u64);
    h
}

/// Enumerate all ordered 2-piece extensions `(e1, e2)` after `next_5` under exact 7-bag
/// transition from residual `bag_mask` (uniform over remaining bag, then fresh uniform 7-bag).
fn enumerate_2reveal_support(bag_mask: u8) -> Vec<String> {
    let m1 = if bag_mask == 0 { 0x7Fu8 } else { bag_mask };
    let mut out = Vec::new();
    for p1 in 0..7u8 {
        if (m1 & (1u8 << p1)) == 0 {
            continue;
        }
        let rem1 = m1 & !(1u8 << p1);
        let m2 = if rem1 == 0 { 0x7Fu8 } else { rem1 };
        for p2 in 0..7u8 {
            if (m2 & (1u8 << p2)) == 0 {
                continue;
            }
            out.push(format!("{}{}", piece_char(p1), piece_char(p2)));
        }
    }
    out
}

fn build_generator_cfg(sm: Arc<SpatialValueModel>) -> BeamConfig {
    let mut cfg = BeamConfig::default();
    cfg.beam_width = 24;
    cfg.max_per_root = 8;
    cfg.rollout_top_k = 0;
    cfg.rollout_horizon = 0;
    cfg.rollout_samples = 0;
    cfg.rerank_roots = 0;
    cfg.pimc_worlds = 0;
    cfg.pimc_horizon = 0;
    cfg.root_pimc_prescreen_worlds = 0;
    cfg.root_pimc_worlds = 0;
    cfg.bag_det_extend = true;
    cfg.fog_spawn = false;
    cfg.endgame_solver = false;
    cfg.endgame_wide = false;
    cfg.simulate_cheese_spawn = true;
    cfg.spatial_model = Some(sm);
    cfg.exact_mlp_bound = true;
    cfg.jstris_official_rules = true;
    cfg.no_hallucinated_goal = true;
    cfg
}

#[derive(Serialize, Deserialize, Clone)]
struct EntryObs {
    board_rows_bottom_up: Vec<String>,
    board_rows_u16: Vec<u16>,
    deadline_row: String,
    g_vis: u8,
    cap_h: u8,
    current: String,
    hold: Option<String>,
    next_5: Vec<String>,
    current_and_next_5: String,
    bag_mask: u8,
    pieces_locked_n: u16,
    r_true: u16,
    w_true: i16,
    unspawned_garbage: u16,
    legal_obs_hash: String,
    k_window_known: usize,
    k_window_2reveal: usize,
    z_budget_at_k8: u8,
    support_2reveal: Vec<String>,
    support_2reveal_denom: usize,
}

#[derive(Serialize, Deserialize, Clone)]
struct PanelCase {
    schema: String,
    case_id: String,
    split: String,
    source_index: usize,
    source_seed: u64,
    regime_target: String,
    captured: bool,
    miss_reason: Option<String>,
    ruleset: String,
    generator_policy: String,
    bc4_sha256: String,
    entry: Option<EntryObs>,
    prefix_replay_verified: bool,
    prefix_inputs_len: usize,
    prefix_inputs: Vec<Vec<String>>,
    gen_cpu_us: u64,
}

fn verify_prefix_replay(seed: u64, prefix_strs: &[Vec<String>], expected_obs: &EntryObs) -> bool {
    let mut st = Stacker::new(Ruleset::jstris_180().into(), BSConfig::jstris_100l(Some(seed)));
    let mut tracker = BagTracker::new();
    let mut ds_tot = 0usize;
    for mv in prefix_strs {
        let snap = match st.snapshot() {
            Some(s) => s,
            None => return false,
        };
        let _ = tracker.observe(snap.hold, &snap.queue);
        let mut inps: Vec<Input> = mv.iter().map(|s| str_to_input(s)).collect();
        if inps.pop() != Some(Input::HD) {
            return false;
        }
        st.run(inps);
        let (_, ds) = st.hard_drop();
        if st.is_top_out() {
            return false;
        }
        ds_tot += ds;
    }
    let snap = match st.snapshot() {
        Some(s) => s,
        None => return false,
    };
    let bm = tracker.observe(snap.hold, &snap.queue);
    let g_vis = st.garbage_rows() as u16;
    let fb = FastBoard::from_basic_matrix(&snap.matrix, g_vis);
    let q6: Vec<u8> = snap.queue.iter().take(6).map(|&c| color_to_idx(c) as u8).collect();
    let rem_g = 100usize.saturating_sub(ds_tot) as u16;
    let h = format!("{:016x}", legal_obs_hash(&fb, snap.hold.map(|c| color_to_idx(c) as u8), &q6, bm, g_vis, rem_g));
    h == expected_obs.legal_obs_hash
        && g_vis as u8 == expected_obs.g_vis
        && rem_g == expected_obs.r_true
        && bm == expected_obs.bag_mask
}

fn generate_one_source(
    ai: &mut FastAI,
    split: &'static str,
    source_index: usize,
    seed: u64,
    regime_target: &'static str,
) -> PanelCase {
    let t0 = thread_cpu_us();
    let mut st = Stacker::new(Ruleset::jstris_180().into(), BSConfig::jstris_100l(Some(seed)));
    let mut tracker = BagTracker::new();
    let mut ds_tot = 0usize;
    let mut pcs = 0usize;
    let mut prefix_inputs: Vec<Vec<String>> = Vec::with_capacity(200);

    let want_endgame = regime_target == "true_endgame_finite";

    while ds_tot < 100 && st.current_piece_type().is_some() && !st.is_top_out() && pcs < MAX_ROLLIN_PIECES {
        let snap = match st.snapshot() {
            Some(s) => s,
            None => break,
        };
        let bm = tracker.observe(snap.hold, &snap.queue);
        let rem_g = 100usize.saturating_sub(ds_tot) as u16;
        let g_vis = st.garbage_rows() as u16;
        let fb = FastBoard::from_basic_matrix(&snap.matrix, g_vis);
        let cap_h = fb.rows.saturating_sub(fb.garbage_rows);
        let dl_empty = st.deadline().iter().all(|&c| c == ' ');
        let w_true: i16 = 161i16 - (pcs as i16) - (rem_g as i16);

        let g_ok = g_vis >= 4 && g_vis <= 6;
        let hold_ok = snap.hold.is_some();
        let cap_ok = cap_h <= 3;
        let regime_ok = if want_endgame {
            rem_g == g_vis
        } else {
            rem_g > g_vis && w_true >= 0
        };

        if g_ok && hold_ok && cap_ok && dl_empty && fb.rows < 20 && regime_ok {
            let mut board_rows_bottom_up = Vec::with_capacity(fb.rows as usize);
            let mut board_rows_u16 = vec![0u16; 20];
            for r in 0..(fb.rows as usize) {
                let mask = fb.data[r] & 0x3FF;
                board_rows_u16[r] = mask;
                let ch = if r < (fb.garbage_rows as usize) { 'G' } else { 'H' };
                let row_s: String = (0..10)
                    .map(|c| if (mask & (1u16 << c)) != 0 { ch } else { '.' })
                    .collect();
                board_rows_bottom_up.push(row_s);
            }
            let deadline_row: String = st
                .deadline()
                .iter()
                .map(|&c| if c == ' ' { '.' } else { c })
                .collect();
            let q6: Vec<u8> = snap.queue.iter().take(6).map(|&c| color_to_idx(c) as u8).collect();
            let cur_s = piece_char(q6[0]).to_string();
            let next_5: Vec<String> = q6[1..6].iter().map(|&p| piece_char(p).to_string()).collect();
            let current_and_next_5: String = q6.iter().map(|&p| piece_char(p)).collect();
            let hold_idx = snap.hold.map(|c| color_to_idx(c) as u8);
            let hold_s = hold_idx.map(|p| piece_char(p).to_string());
            let h_hex = format!("{:016x}", legal_obs_hash(&fb, hold_idx, &q6, bm, g_vis, rem_g));
            let support_2reveal = enumerate_2reveal_support(bm);
            let support_denom = support_2reveal.len();
            let k_known = if bm.count_ones() == 1 { 7 } else { 6 };

            let entry = EntryObs {
                board_rows_bottom_up,
                board_rows_u16,
                deadline_row,
                g_vis: g_vis as u8,
                cap_h,
                current: cur_s,
                hold: hold_s,
                next_5,
                current_and_next_5,
                bag_mask: bm,
                pieces_locked_n: pcs as u16,
                r_true: rem_g,
                w_true,
                unspawned_garbage: 100usize.saturating_sub(st.garbage_spawned()) as u16,
                legal_obs_hash: h_hex,
                k_window_known: k_known,
                k_window_2reveal: 8,
                z_budget_at_k8: 8u8.saturating_sub(g_vis as u8),
                support_2reveal,
                support_2reveal_denom: support_denom,
            };
            let verified = verify_prefix_replay(seed, &prefix_inputs, &entry);
            assert!(verified, "FATAL: prefix replay verification failed for seed {}", seed);

            return PanelCase {
                schema: PANEL_SCHEMA.to_string(),
                case_id: format!("p1_{}_{:02}_{}", split, source_index, seed),
                split: split.to_string(),
                source_index,
                source_seed: seed,
                regime_target: regime_target.to_string(),
                captured: true,
                miss_reason: None,
                ruleset: "jstris_100l_180_official".to_string(),
                generator_policy: "bc4_beam24_det_v1".to_string(),
                bc4_sha256: BC4_SHA256.to_string(),
                entry: Some(entry),
                prefix_replay_verified: verified,
                prefix_inputs_len: prefix_inputs.len(),
                prefix_inputs,
                gen_cpu_us: thread_cpu_us().saturating_sub(t0),
            };
        }

        let ctx = GameContext {
            garbage_rows: Some(g_vis),
            remaining_garbage: Some(rem_g),
            next_bag_mask: Some(bm),
        };
        let mut mv = match ai.search_with_ctx(&snap, ctx) {
            Some(r) => r.inputs,
            None => break,
        };
        let mv_strs: Vec<String> = mv.iter().map(|&i| input_to_str(i).to_string()).collect();
        if mv.pop() != Some(Input::HD) {
            break;
        }
        prefix_inputs.push(mv_strs);
        st.run(mv);
        let (_, ds) = st.hard_drop();
        pcs += 1;
        ds_tot += ds;
    }

    let reason = if st.is_top_out() {
        "TOP_OUT_BEFORE_ENTRY"
    } else if ds_tot >= 100 {
        "FINISHED_100L_WITHOUT_MATCHING_ENTRY"
    } else if pcs >= MAX_ROLLIN_PIECES {
        "EXCEEDED_260_PIECES_CAP"
    } else {
        "SEARCH_TERMINATED_EARLY"
    };

    PanelCase {
        schema: PANEL_SCHEMA.to_string(),
        case_id: format!("p1_{}_{:02}_{}", split, source_index, seed),
        split: split.to_string(),
        source_index,
        source_seed: seed,
        regime_target: regime_target.to_string(),
        captured: false,
        miss_reason: Some(reason.to_string()),
        ruleset: "jstris_100l_180_official".to_string(),
        generator_policy: "bc4_beam24_det_v1".to_string(),
        bc4_sha256: BC4_SHA256.to_string(),
        entry: None,
        prefix_replay_verified: false,
        prefix_inputs_len: prefix_inputs.len(),
        prefix_inputs: Vec::new(),
        gen_cpu_us: thread_cpu_us().saturating_sub(t0),
    }
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let out_dir = args.get(1).map(|s| s.as_str()).unwrap_or("research/p1_shared");
    let threads: usize = args.get(2).and_then(|s| s.parse().ok()).unwrap_or(2);

    let t_wall = Instant::now();
    let mut sm = SpatialValueModel::load_from_file(BC4_PATH).expect("load BC-4");
    sm.prepare_fast();
    let sm_arc = Arc::new(sm);

    // 48 pre-frozen fresh sources: 24 dev (2026120001..=24) + 24 val (2026121001..=24)
    // Odd index => true_endgame_finite (12 dev + 12 val); Even index => midgame_continuous_refill (12 dev + 12 val)
    let mut jobs: Vec<(&'static str, usize, u64, &'static str)> = Vec::with_capacity(48);
    for i in 1..=24usize {
        let regime = if i % 2 == 1 { "true_endgame_finite" } else { "midgame_continuous_refill" };
        jobs.push(("dev", i, 2026120000u64 + i as u64, regime));
    }
    for i in 1..=24usize {
        let regime = if i % 2 == 1 { "true_endgame_finite" } else { "midgame_continuous_refill" };
        jobs.push(("val", i, 2026121000u64 + i as u64, regime));
    }

    let results: Arc<Mutex<Vec<PanelCase>>> = Arc::new(Mutex::new(Vec::with_capacity(48)));
    let next_j = std::sync::atomic::AtomicUsize::new(0);
    let tot_cpu_us = std::sync::atomic::AtomicU64::new(0);

    std::thread::scope(|s| {
        for _ in 0..threads.max(1).min(jobs.len()) {
            let sm_ref = Arc::clone(&sm_arc);
            let jobs_ref = jobs.as_slice();
            let res_ref = Arc::clone(&results);
            let nj = &next_j;
            let cpu_ref = &tot_cpu_us;
            s.spawn(move || {
                let mut ai = FastAI::new(build_generator_cfg(Arc::clone(&sm_ref)));
                loop {
                    let ji = nj.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
                    if ji >= jobs_ref.len() {
                        break;
                    }
                    let (split, idx, seed, regime) = jobs_ref[ji];
                    let pc = generate_one_source(&mut ai, split, idx, seed, regime);
                    cpu_ref.fetch_add(pc.gen_cpu_us, std::sync::atomic::Ordering::Relaxed);
                    res_ref.lock().unwrap().push(pc);
                }
            });
        }
    });

    let mut all = results.lock().unwrap();
    all.sort_by_key(|c| (if c.split == "dev" { 0u8 } else { 1u8 }, c.source_index));

    std::fs::create_dir_all(out_dir).expect("create out_dir");
    let dev_path = format!("{}/panel_v1_dev24.jsonl", out_dir);
    let val_path = format!("{}/panel_v1_val24.jsonl", out_dir);
    let mut f_dev = BufWriter::new(File::create(&dev_path).expect("create dev jsonl"));
    let mut f_val = BufWriter::new(File::create(&val_path).expect("create val jsonl"));

    let mut dev_cap = 0usize;
    let mut val_cap = 0usize;
    for c in all.iter() {
        if c.split == "dev" {
            if c.captured { dev_cap += 1; }
            serde_json::to_writer(&mut f_dev, c).unwrap();
            writeln!(f_dev).unwrap();
        } else {
            if c.captured { val_cap += 1; }
            serde_json::to_writer(&mut f_val, c).unwrap();
            writeln!(f_val).unwrap();
        }
    }
    f_dev.flush().unwrap();
    f_val.flush().unwrap();

    let cpu_s = (tot_cpu_us.load(std::sync::atomic::Ordering::Relaxed) as f64) / 1e6;
    println!(
        "DONE P1 Shared 48-Source Panel: dev={}/24 captured, val={}/24 captured | Thread CPU={:.2}s ({:.4} CPU-h) | Wall={:.2}s | Peak RSS={} KiB",
        dev_cap,
        val_cap,
        cpu_s,
        cpu_s / 3600.0,
        t_wall.elapsed().as_secs_f64(),
        peak_rss_kib()
    );
}
