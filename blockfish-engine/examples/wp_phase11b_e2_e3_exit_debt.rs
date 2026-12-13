//! Phase 11B (E2/E3): Continuous-Refill Local Core (No Global `r` in Midgame) + Exit-Debt Decomposition.
//!
//! Fresh locked unseen seeds: `660001..=660012` (12 seeds; NEVER reuses `430001..=430016` or `650001..=650016`).
//! All arms use `decouple_crn_seed_from_r = true` (per E1) so numerical `r` hash noise is strictly eliminated.
//!
//! Part 1 (Full 100L Paired Test):
//! - `M1_TrueR_Formal`: Full `BC-4` with true `rem_g`, `simulate_cheese_spawn = true`, `decouple_crn_seed_from_r = true`.
//! - `M0_ContLocal_NoR`: Midgame local core NEVER receives global `rem_g` (fixed `r_model = 53` whenever `rem_g > 9`),
//!   with `simulate_cheese_spawn = true`; outer task controller hands off true `rem_g` ONLY when `rem_g <= 9 && rem_g == g_vis`.
//!
//! Part 2 (E2/E3 Midgame 9L Segment + Common-Evaluator 9L Exit-Debt Decomposition from `ds_tot == 30`):
//! - Compares `M0_ContLocal_NoR`, `M1_TrueR_Formal`, and `M2_FiniteDrain_NoRefill` (`r_model = g_vis`,
//!   `simulate_cheese_spawn = false`, `endgame_solver = false`, `endgame_wide = false`) over Segment 1 (`9L` under official refill),
//!   then measures Segment 2 (`next 9L`) from each arm's exit state under a COMMON frozen `M1_TrueR_Formal` evaluator.

use std::sync::{Arc, Mutex};
use std::time::Instant;

use block_stacker::{Config as BSConfig, Ruleset, Stacker};
use blockfish::ai::beam::{BeamConfig, GameContext};
use blockfish::ai::fast::{color_to_idx, FastBoard};
use blockfish::ai::spatial_val::SpatialValueModel;
use blockfish::ai::FastAI;
use blockfish::{Color, Input, StackerExt};

const BC4_PATH: &str = "models/spatial_bc4.txt";
const SEED_BASE: u64 = 660001;
const NUM_SEEDS: usize = 12;

fn thread_cpu_us() -> u64 {
    if let Ok(s) = std::fs::read_to_string("/proc/thread-self/stat") {
        if let Some(rp) = s.rfind(')') {
            let fields: Vec<&str> = s[rp + 2..].split_whitespace().collect();
            if fields.len() > 12 {
                let utime: u64 = fields[11].parse().unwrap_or(0);
                let stime: u64 = fields[12].parse().unwrap_or(0);
                return (utime + stime) * 10_000;
            }
        }
    }
    0
}

#[derive(Clone)]
struct BagTracker {
    prev_len: usize,
    prev_tail: Vec<Color>,
    rem_mask: u8,
    initialized: bool,
}

impl BagTracker {
    fn new() -> Self {
        Self { prev_len: 0, prev_tail: Vec::new(), rem_mask: 0x7F, initialized: false }
    }
    fn consume(&mut self, c: Color) {
        let bit = 1u8 << color_to_idx(c);
        if (self.rem_mask & bit) != 0 {
            self.rem_mask &= !bit;
            if self.rem_mask == 0 {
                self.rem_mask = 0x7F;
            }
        } else {
            self.rem_mask = 0x7F & !bit;
        }
    }
    fn observe(&mut self, hold: Option<Color>, queue: &[Color]) -> u8 {
        if !self.initialized {
            self.initialized = true;
            if let Some(h) = hold {
                self.consume(h);
            }
            for &c in queue {
                self.consume(c);
            }
        } else if !queue.is_empty() {
            let max_ov = self.prev_tail.len().min(queue.len());
            let mut matched = 0usize;
            for ov in (1..=max_ov).rev() {
                if self.prev_tail[self.prev_tail.len() - ov..] == queue[..ov] {
                    matched = ov;
                    break;
                }
            }
            for &c in &queue[matched..] {
                self.consume(c);
            }
        }
        self.prev_len = queue.len();
        self.prev_tail = queue.to_vec();
        self.rem_mask
    }
}

fn build_decoupled_cfg(sm: Arc<SpatialValueModel>, finite_drain: bool) -> BeamConfig {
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
    cfg.endgame_solver = !finite_drain;
    cfg.endgame_wide = !finite_drain;
    cfg.simulate_cheese_spawn = !finite_drain;
    cfg.spatial_model = Some(sm);
    cfg.exact_mlp_bound = true;
    cfg.jstris_official_rules = true;
    cfg.no_hallucinated_goal = true;
    cfg.root_pimc_cvar_pct = 25;
    cfg.decouple_crn_seed_from_r = true;
    cfg
}

/// Play `delta_g` garbage clears starting from `(st, tracker)` using the specified mode.
/// `mode`: 0 = M0_ContLocal_NoR (`r_model=53` when `rem_g>9`), 1 = M1_TrueR_Formal, 2 = M2_FiniteDrain_NoRefill (`r_model=g_vis`).
fn run_segment(
    st: &mut Stacker,
    tracker: &mut BagTracker,
    ai: &mut FastAI,
    ds_start: usize,
    target_ds: usize,
    mode: u8,
) -> (usize, usize, bool, f64) {
    let t0 = thread_cpu_us();
    let mut ds_tot = ds_start;
    let mut pcs = 0usize;
    while ds_tot < target_ds && !st.is_top_out() && st.current_piece_type().is_some() && pcs < 320 {
        let rem_g = 100usize.saturating_sub(ds_tot);
        let g_vis = st.garbage_rows();
        let snap = st.snapshot().unwrap();
        assert_eq!(snap.queue.len(), 6, "strict legal Next-5 violation");
        let bm = tracker.observe(snap.hold, &snap.queue);
        let r_model = match mode {
            0 => {
                if rem_g <= 9 && rem_g == g_vis {
                    rem_g as u16
                } else {
                    53u16
                }
            }
            1 => rem_g as u16,
            _ => g_vis as u16,
        };
        let ctx = GameContext {
            garbage_rows: Some(g_vis as u16),
            remaining_garbage: Some(r_model),
            next_bag_mask: Some(bm),
        };
        let mut mv = match ai.search_with_ctx(&snap, ctx) {
            Some(r) => r.inputs,
            None => break,
        };
        assert_eq!(mv.pop(), Some(Input::HD));
        st.run(mv);
        let (_, ds) = st.hard_drop();
        pcs += 1;
        ds_tot += ds;
    }
    let ok = ds_tot >= target_ds && !st.is_top_out();
    let cpu_ms = (thread_cpu_us().saturating_sub(t0) as f64) / 1000.0;
    (pcs, ds_tot, ok, cpu_ms)
}

fn eval_seed(
    seed: u64,
    ai_cont: &mut FastAI,
    ai_fin: &mut FastAI,
    m0_only: bool,
) -> (String, Vec<String>) {
    let t_wall = Instant::now();

    // Run M0_ContLocal_NoR from piece 0 to 100L independently
    let mut st_m0 = Stacker::new(Ruleset::jstris_180().into(), BSConfig::jstris_100l(Some(seed)));
    let mut tr_m0 = BagTracker::new();
    let (m0_pcs, _ds0_end, ok_m0, cpu_m0_ms) = run_segment(&mut st_m0, &mut tr_m0, ai_cont, 0, 100, 0);
    let m0_ok = u8::from(ok_m0);
    let m0_cpu_s = cpu_m0_ms / 1000.0;

    if m0_only {
        let full_row = format!(
            "FULL100,{},0,0,{},{},0,0.0,{:.1},{:.1}",
            seed, m0_ok, m0_pcs, m0_cpu_s, t_wall.elapsed().as_secs_f64()
        );
        return (full_row, Vec::new());
    }

    // === PART 1: Full 100L Paired Comparison (M1_TrueR_Formal vs M0_ContLocal_NoR) ===
    let mut st_m1 = Stacker::new(Ruleset::jstris_180().into(), BSConfig::jstris_100l(Some(seed)));
    let mut tr_m1 = BagTracker::new();
    let (p1_pre, ds_mid, ok_pre, cpu_m1_pre) = run_segment(&mut st_m1, &mut tr_m1, ai_cont, 0, 30, 1);

    let st_mid_entry = st_m1.clone();
    let tr_mid_entry = tr_m1.clone();
    let (p1_rest, _ds1_end, ok_m1_rest, cpu_m1_rest) = if ok_pre {
        run_segment(&mut st_m1, &mut tr_m1, ai_cont, ds_mid, 100, 1)
    } else {
        (0, ds_mid, false, 0.0)
    };
    let m1_ok = u8::from(ok_pre && ok_m1_rest);
    let m1_pcs = p1_pre + p1_rest;
    let m1_cpu_s = (cpu_m1_pre + cpu_m1_rest) / 1000.0;

    let full_row = format!(
        "FULL100,{},{},{},{},{},{},{:.1},{:.1},{:.1}",
        seed, m1_ok, m1_pcs, m0_ok, m0_pcs, (m0_pcs as i64) - (m1_pcs as i64),
        m1_cpu_s, m0_cpu_s, t_wall.elapsed().as_secs_f64()
    );

    // === PART 2: E2/E3 Exit-Debt Decomposition from identical ds_mid (~30L) ===
    let mut seg_rows = Vec::new();
    if ok_pre {
        let seg1_target = (ds_mid + 9).min(100);
        let seg2_target = (seg1_target + 9).min(100);
        for &(arm_name, mode) in &[
            ("M0_ContLocal_NoR", 0u8),
            ("M1_TrueR_Formal", 1u8),
            ("M2_FiniteDrain_NoRefill", 2u8),
        ] {
            let mut st_s = st_mid_entry.clone();
            let mut tr_s = tr_mid_entry.clone();
            let ai_seg1 = if mode == 2 { &mut *ai_fin } else { &mut *ai_cont };
            let (pcs1, ds1, ok1, cpu1_ms) = run_segment(&mut st_s, &mut tr_s, ai_seg1, ds_mid, seg1_target, mode);

            let (exit_rows, exit_g, exit_cap) = if let Some(sn) = st_s.snapshot() {
                let fb = FastBoard::from_basic_matrix(&sn.matrix, st_s.garbage_rows() as u16);
                (fb.rows, fb.garbage_rows, fb.rows.saturating_sub(fb.garbage_rows))
            } else {
                (0, 0, 0)
            };

            let (pcs2, _ds2, ok2, cpu2_ms) = if ok1 {
                run_segment(&mut st_s, &mut tr_s, ai_cont, ds1, seg2_target, 1)
            } else {
                (0, ds1, false, 0.0)
            };

            seg_rows.push(format!(
                "EXIT,{},{},{},{},{},{},{},{},{},{},{},{:.1},{:.1}",
                seed, arm_name, ds_mid, u8::from(ok1), pcs1,
                exit_rows, exit_g, exit_cap,
                u8::from(ok2), pcs2, pcs1 + pcs2,
                cpu1_ms / 1000.0, cpu2_ms / 1000.0
            ));
        }
    }

    (full_row, seg_rows)
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let start_idx: usize = args.get(1).and_then(|s| s.parse().ok()).unwrap_or(0);
    let count: usize = args.get(2).and_then(|s| s.parse().ok()).unwrap_or(NUM_SEEDS);
    let threads: usize = args.get(3).and_then(|s| s.parse().ok()).unwrap_or(4);
    let m0_only: bool = args.get(4).map(|s| s == "m0_only").unwrap_or(false);

    let mut sm = SpatialValueModel::load_from_file(BC4_PATH).expect("load BC-4");
    sm.prepare_fast();
    let sm_arc = Arc::new(sm);

    let seeds: Vec<u64> = (start_idx..(start_idx + count).min(NUM_SEEDS))
        .map(|i| SEED_BASE + i as u64)
        .collect();

    let out_full: Arc<Mutex<Vec<String>>> = Arc::new(Mutex::new(Vec::new()));
    let out_exit: Arc<Mutex<Vec<String>>> = Arc::new(Mutex::new(Vec::new()));
    let next_i = std::sync::atomic::AtomicUsize::new(0);

    std::thread::scope(|s| {
        for _ in 0..threads.max(1).min(seeds.len().max(1)) {
            let sm_ref = Arc::clone(&sm_arc);
            let seeds_ref = seeds.as_slice();
            let of = Arc::clone(&out_full);
            let oe = Arc::clone(&out_exit);
            let ni = &next_i;
            s.spawn(move || {
                let mut ai_cont = FastAI::new(build_decoupled_cfg(Arc::clone(&sm_ref), false));
                let mut ai_fin = FastAI::new(build_decoupled_cfg(Arc::clone(&sm_ref), true));
                loop {
                    let idx = ni.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
                    if idx >= seeds_ref.len() {
                        break;
                    }
                    let (f_row, e_rows) = eval_seed(seeds_ref[idx], &mut ai_cont, &mut ai_fin, m0_only);
                    of.lock().unwrap().push(f_row);
                    oe.lock().unwrap().extend(e_rows);
                }
            });
        }
    });

    println!("FULL_HDR,seed,m1_ok,m1_pcs,m0_ok,m0_pcs,delta_m0_m1,m1_cpu_s,m0_cpu_s,wall_s");
    let mut fr = out_full.lock().unwrap();
    fr.sort();
    for r in fr.iter() {
        println!("{}", r);
    }
    println!("EXIT_HDR,seed,arm,ds_mid,ok1,pcs_seg1,exit_rows,exit_g,exit_cap,ok2,pcs_seg2,tot_18l,cpu1_s,cpu2_s");
    for r in out_exit.lock().unwrap().iter() {
        println!("{}", r);
    }
}
