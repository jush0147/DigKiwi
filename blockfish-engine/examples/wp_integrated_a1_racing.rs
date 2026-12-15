//! Astra + Neon Independent Integrated Candidate (`A1 LandingCache` + `Racing_CRN_M`):
//! 2x2 Factorial Verification, Turn-by-Turn Trajectory Hash Identity, and v3.3 Left-Tail Benchmark.
//!
//! Arms (independent toggles, default L0_Formal untouched):
//!   - `A0_R0`: Original `L0_Formal` (`LandingCache::Off`, `Racing = Off`)
//!   - `A1_R0`: Astra A1 only (`LandingCache::On`, `Racing = Off`)
//!   - `A0_R1`: Neon Racing M only (`LandingCache::Off`, `Racing = CRN_M(4,8,120,60)`)
//!   - `A1_R1`: Integrated Candidate (`LandingCache::On`, `Racing = CRN_M(4,8,120,60)`)
//!   - `A1V_R0` / `A1V_R1`: Same with `LandingCache::Verify` (differential check on every cache lookup)
//!
//! Source kernels:
//!   - `uniform`: `jstris_first_bag = false` (Jstris v3.3 uniform first-bag)
//!   - `reject`:  `jstris_first_bag = true`  (legacy simulator SZ/ZS rejection)
//!
//! Run modes:
//!   - `full`:       play full 100L to completion while recording BOTH `n+r>161` and sound `non-O` stop checkpoints
//!   - `attempt161`: stop immediately when sound `non-O` upper bound proves `<= 161` impossible
//!
//! Usage:
//!   wp_integrated_a1_racing <arm> <source:uniform|reject> <mode:full|attempt161> <seed_start> <count> <csv_out>

use block_stacker::{Config as BSConfig, Ruleset, Stacker};
use blockfish::{
    ai::{BagTracker, BeamConfig, FastAI, GameContext, LandingCache, SpatialValueModel},
    Color, Input, StackerExt as _,
};
use std::fs::OpenOptions;
use std::io::{BufWriter, Write};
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

fn build_arm(arm: &str, sm: Arc<SpatialValueModel>) -> (BeamConfig, LandingCache) {
    let mut cfg = build_l0_formal_cfg(sm);
    match arm {
        "A0_R0" => (cfg, LandingCache::Off),
        "A1_R0" => (cfg, LandingCache::On),
        "A1V_R0" => (cfg, LandingCache::Verify),
        "A0_R1" => {
            cfg.root_pimc_world_major = true;
            cfg.root_pimc_racing_mode = 1;
            cfg.root_pimc_racing_w1 = 4;
            cfg.root_pimc_racing_w2 = 8;
            cfg.root_pimc_racing_p1 = 120;
            cfg.root_pimc_racing_p2 = 60;
            (cfg, LandingCache::Off)
        }
        "A1_R1" | "A1_R1_C25" => {
            cfg.root_pimc_world_major = true;
            cfg.root_pimc_racing_mode = 1;
            cfg.root_pimc_racing_w1 = 4;
            cfg.root_pimc_racing_w2 = 8;
            cfg.root_pimc_racing_p1 = 120;
            cfg.root_pimc_racing_p2 = 60;
            cfg.root_pimc_cvar_pct = 25;
            (cfg, LandingCache::On)
        }
        "A1_R1_C0" => {
            cfg.root_pimc_world_major = true;
            cfg.root_pimc_racing_mode = 1;
            cfg.root_pimc_racing_w1 = 4;
            cfg.root_pimc_racing_w2 = 8;
            cfg.root_pimc_racing_p1 = 120;
            cfg.root_pimc_racing_p2 = 60;
            cfg.root_pimc_cvar_pct = 0;
            (cfg, LandingCache::On)
        }
        "A1_R1_CM25" => {
            cfg.root_pimc_world_major = true;
            cfg.root_pimc_racing_mode = 1;
            cfg.root_pimc_racing_w1 = 4;
            cfg.root_pimc_racing_w2 = 8;
            cfg.root_pimc_racing_p1 = 120;
            cfg.root_pimc_racing_p2 = 60;
            cfg.root_pimc_cvar_pct = -25;
            (cfg, LandingCache::On)
        }
        "A1_R1_CM50" => {
            cfg.root_pimc_world_major = true;
            cfg.root_pimc_racing_mode = 1;
            cfg.root_pimc_racing_w1 = 4;
            cfg.root_pimc_racing_w2 = 8;
            cfg.root_pimc_racing_p1 = 120;
            cfg.root_pimc_racing_p2 = 60;
            cfg.root_pimc_cvar_pct = -50;
            (cfg, LandingCache::On)
        }
        "A1V_R1" => {
            cfg.root_pimc_world_major = true;
            cfg.root_pimc_racing_mode = 1;
            cfg.root_pimc_racing_w1 = 4;
            cfg.root_pimc_racing_w2 = 8;
            cfg.root_pimc_racing_p1 = 120;
            cfg.root_pimc_racing_p2 = 60;
            (cfg, LandingCache::Verify)
        }
        other => panic!("Unknown arm: {}", other),
    }
}

/// Mathematically sound upper bound on garbage lines clearable in `rem_locks` locks:
/// - Adjacent garbage holes differ -> at most 1 garbage line cleared per lock.
/// - O-piece cannot clear a single-hole garbage line -> only non-O pieces can dig.
/// - With non-empty hold: can access `hold` + first `rem_locks` stream pieces.
/// - With empty hold: can access first `rem_locks + 1` stream pieces.
/// - In the current partial 7-bag (`bag_mask`), optimistically prioritize non-O pieces;
///   each subsequent full 7-bag has 6 non-O pieces, and any final partial bag has `min(6, rem)` non-O.
fn max_non_o_digs(rem_locks: usize, hold: Option<Color>, queue: &[Color], bag_mask: u8) -> usize {
    if rem_locks == 0 {
        return 0;
    }
    let mut non_o = 0usize;
    let stream_budget = if let Some(h) = hold {
        if h.as_char() != 'O' {
            non_o += 1;
        }
        rem_locks
    } else {
        rem_locks + 1
    };

    let known_take = stream_budget.min(queue.len());
    for &c in &queue[..known_take] {
        if c.as_char() != 'O' {
            non_o += 1;
        }
    }
    let mut need = stream_budget - known_take;
    if need > 0 {
        // Bit 1 in bag_mask is Color::O (`['I','O','T','S','Z','J','L']`)
        let bag_total = bag_mask.count_ones() as usize;
        let bag_non_o = (bag_mask & !(1u8 << 1)).count_ones() as usize;
        if bag_total > 0 {
            let take = need.min(bag_total);
            non_o += take.min(bag_non_o);
            need -= take;
        }
        if need > 0 {
            let full_bags = need / 7;
            let rem_tail = need % 7;
            non_o += full_bags * 6 + rem_tail.min(6);
        }
    }
    non_o.min(rem_locks)
}

#[inline]
fn fnv1a_128_update(mut h: u128, bytes: &[u8]) -> u128 {
    for &b in bytes {
        h ^= b as u128;
        h = h.wrapping_mul(0x0000000001000000000000000000013B);
    }
    h
}

fn make_stacker(seed: u64, source: &str) -> Stacker {
    let mut bs_cfg = BSConfig::jstris_100l(Some(seed));
    match source {
        "uniform" => bs_cfg.jstris_first_bag = false,
        "reject" => bs_cfg.jstris_first_bag = true,
        other => panic!("Unknown source kernel: {}", other),
    }
    Stacker::new(Ruleset::jstris_180().into(), bs_cfg)
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    if args.len() < 7 {
        eprintln!(
            "Usage: {} <arm> <source:uniform|reject> <mode:full|attempt161> <seed_start> <count> <csv_out>",
            args[0]
        );
        std::process::exit(1);
    }
    let arms_arg = args[1].clone();
    let arms_list: Vec<String> = arms_arg.split(',').map(|s| s.trim().to_string()).collect();
    let source = args[2].clone();
    let mode = args[3].clone();
    let seed_start: u64 = args[4].parse().expect("seed_start");
    let count: usize = args[5].parse().expect("count");
    let csv_out = args[6].clone();

    let mut sm = SpatialValueModel::load_from_file(BC4_PATH).expect("load BC-4");
    sm.prepare_fast();
    let sm_arc = Arc::new(sm);

    let seeds: Vec<u64> = (0..count).map(|i| seed_start + i as u64).collect();
    if let Some(parent) = Path::new(&csv_out).parent() {
        std::fs::create_dir_all(parent).ok();
    }
    let need_header = !Path::new(&csv_out).exists()
        || std::fs::metadata(&csv_out).map_or(true, |m| m.len() == 0);
    let file = OpenOptions::new()
        .create(true)
        .append(true)
        .open(&csv_out)
        .expect("open csv_out");
    let writer = Arc::new(Mutex::new(BufWriter::new(file)));
    if need_header {
        let mut w = writer.lock().unwrap();
        writeln!(
            w,
            "arm,source,mode,seed,status,pieces,ds_cleared,pimc_turns,s1_nodes,pimc_nodes,pimc_world_evals,pimc_max_world_evals,thread_cpu_s,wall_s,ss_naive_turn,ss_naive_cpu_s,ss_nono_turn,ss_nono_cpu_s,traj_hash128,peak_rss_kib"
        )
        .unwrap();
        w.flush().unwrap();
    }

    let avail_cpus = std::thread::available_parallelism().map(|n| n.get()).unwrap_or(2);
    let n_threads = avail_cpus.min(seeds.len().max(1));
    let chunk_sz = (seeds.len() + n_threads - 1) / n_threads;

    for arm in arms_list {
    std::thread::scope(|s| {
        for chunk in seeds.chunks(chunk_sz.max(1)) {
            let sm_ref = Arc::clone(&sm_arc);
            let w_ref = Arc::clone(&writer);
            let arm_c = arm.clone();
            let src_c = source.clone();
            let mode_c = mode.clone();
            s.spawn(move || {
                let (cfg, lc) = build_arm(&arm_c, sm_ref);
                let mut ai = FastAI::new(cfg);
                ai.set_landing_cache(lc);

                for &seed in chunk {
                    let t_wall = Instant::now();
                    let t_cpu0 = thread_cpu_us();
                    let mut st = make_stacker(seed, &src_c);
                    let mut tracker = BagTracker::new();
                    let mut ds_tot = 0usize;
                    let mut pcs = 0usize;
                    let mut pimc_turns = 0usize;
                    let mut tot_s1_nodes = 0usize;
                    let mut tot_pimc_nodes = 0usize;
                    let mut tot_w_evals = 0usize;
                    let mut tot_w_max = 0usize;
                    let mut ss_naive_turn: Option<usize> = None;
                    let mut ss_naive_cpu_s: Option<f64> = None;
                    let mut ss_nono_turn: Option<usize> = None;
                    let mut ss_nono_cpu_s: Option<f64> = None;
                    let mut excluded_161 = false;
                    let mut traj_hash: u128 = 0x6c62272e07bb014262b821756295c58d;

                    while ds_tot < 100 && pcs < 400 && st.current_piece_type().is_some() && !st.is_top_out() {
                        let rem_g = 100usize.saturating_sub(ds_tot) as u16;
                        let snap = match st.snapshot() {
                            Some(x) => x,
                            None => break,
                        };
                        let bm = tracker.observe(snap.hold, &snap.queue);

                        let rem_locks = 161usize.saturating_sub(pcs);
                        let non_o_cap = max_non_o_digs(rem_locks, snap.hold, &snap.queue, bm);
                        if ss_naive_turn.is_none() && pcs + (rem_g as usize) > 161 {
                            ss_naive_turn = Some(pcs);
                            ss_naive_cpu_s = Some((thread_cpu_us().saturating_sub(t_cpu0) as f64) / 1e6);
                        }
                        if ss_nono_turn.is_none() && (rem_g as usize) > non_o_cap {
                            ss_nono_turn = Some(pcs);
                            ss_nono_cpu_s = Some((thread_cpu_us().saturating_sub(t_cpu0) as f64) / 1e6);
                            if mode_c == "attempt161" {
                                excluded_161 = true;
                                break;
                            }
                        }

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
                        tot_s1_nodes += s1_n;
                        tot_pimc_nodes += pimc_n;
                        if br == "s1_plus_pimc" {
                            pimc_turns += 1;
                            tot_w_evals += we;
                            tot_w_max += wm;
                        }

                        // Cryptographic turn-by-turn trajectory digest (never conflate summary stats with trajectory identity)
                        let turn_sig = format!(
                            "{}:{}:{}:{}:{}:{}:{}:{:?};",
                            pcs,
                            res.best_place.color_idx,
                            res.best_place.norm_i,
                            res.best_place.norm_j,
                            res.best_place.tf.2 as u8,
                            res.best_place.did_hold as u8,
                            res.rating,
                            res.inputs
                        );
                        traj_hash = fnv1a_128_update(traj_hash, turn_sig.as_bytes());

                        let mut mv = res.inputs;
                        if mv.pop() != Some(Input::HD) {
                            break;
                        }
                        st.run(mv);
                        let (_, ds) = st.hard_drop();
                        pcs += 1;
                        ds_tot += ds;
                    }

                    let cpu_s = (thread_cpu_us().saturating_sub(t_cpu0) as f64) / 1e6;
                    let wall_s = t_wall.elapsed().as_secs_f64();
                    let status = if ds_tot >= 100 {
                        if pcs <= 161 { "CLEAR_LE161" } else { "CLEAR" }
                    } else if excluded_161 {
                        "EXCLUDED_161"
                    } else if st.is_top_out() {
                        "TOPOUT"
                    } else {
                        "STOPPED"
                    };
                    let snt = ss_naive_turn.unwrap_or(pcs);
                    let snc = ss_naive_cpu_s.unwrap_or(cpu_s);
                    let snot = ss_nono_turn.unwrap_or(pcs);
                    let snoc = ss_nono_cpu_s.unwrap_or(cpu_s);
                    let rss = peak_rss_kib();

                    let row = format!(
                        "{},{},{},{},{},{},{},{},{},{},{},{},{:.4},{:.4},{},{:.4},{},{:.4},{:032x},{}",
                        arm_c,
                        src_c,
                        mode_c,
                        seed,
                        status,
                        pcs,
                        ds_tot,
                        pimc_turns,
                        tot_s1_nodes,
                        tot_pimc_nodes,
                        tot_w_evals,
                        tot_w_max,
                        cpu_s,
                        wall_s,
                        snt,
                        snc,
                        snot,
                        snoc,
                        traj_hash,
                        rss
                    );
                    println!("{}", row);
                    let mut w = w_ref.lock().unwrap();
                    writeln!(w, "{}", row).unwrap();
                    w.flush().unwrap();
                }
            });
        }
    });
    }
}
