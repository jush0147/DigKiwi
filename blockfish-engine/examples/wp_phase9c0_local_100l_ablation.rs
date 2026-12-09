//! Phase 9C-0: Zero-Training Full 100L Local-Restriction Control (Arms A / B / C)
//!
//! Strictly compares 3 arms sharing the EXACT SAME frozen `BC-4` weights (`models/spatial_bc4.txt`),
//! strict legal Next-5, Official Jstris 180° 100L rules, paired on untouched seeds `430001..=430016`:
//!   - `A_Original`: Production `FastAI_Formal` (knows `true_rem_g`, simulates cheese refill,
//!       enables `endgame_solver`/`endgame_wide` only on true 100L endgame `true_rem_g == g_vis <= 9`).
//!   - `B_LocalRestricted`: Restricts model & planner to visible garbage only (`rem_g = g_vis`,
//!       `simulate_cheese_spawn = false`); strictly disables `endgame_solver`/`endgame_wide` and sets
//!       `force_root_pimc = true` during midgame so NO endgame mechanism fires prematurely; enables
//!       `endgame_solver`/`endgame_wide` ONLY on true 100L endgame (`true_rem_g == g_vis <= 9`).
//!   - `C_LocalEndgameSolver`: Same local restriction (`rem_g = g_vis`, `simulate_cheese_spawn = false`),
//!       but allows `solve_endgame_ds` (`endgame_solver = true, endgame_wide = true`) on every move.
//!
//! Logs:
//!   - `GAME`: per-(seed, arm) pieces, ok, topout, true thread CPU ms, wall ms, nodes, s1/pimc nodes,
//!             exact branch counts, VmRSS/VmHWM kB.
//!   - `GVIS`: per-(seed, arm, g_vis) move counts, CPU ms, nodes, and branch breakdown.
//!   - `MATCH`: on 4 evenly distributed seeds (`430001, 430003, 430005, 430007`), queries B and C on
//!              Arm A's exact visited states to measure unconfounded decision agreement by `g_vis`.
//!
//! CLI: `wp_phase9c0_local_100l_ablation <seed_start_idx> <seed_count> [threads=2]`

use block_stacker::{Config as BSConfig, Ruleset, Stacker};
use blockfish::{
    ai::{fast::FastPlace, BagTracker, BeamConfig, FastAI, GameContext, SpatialValueModel},
    Input, StackerExt as _,
};
use std::fs;
use std::sync::{Arc, Mutex};
use std::time::Instant;

const BC4_PATH: &str = "models/spatial_bc4.txt";

#[repr(C)]
struct Timespec {
    tv_sec: i64,
    tv_nsec: i64,
}

extern "C" {
    fn clock_gettime(clk_id: i32, tp: *mut Timespec) -> i32;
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

fn read_proc_mem_kb() -> (u64, u64) {
    let mut vmrss = 0u64;
    let mut vmhwm = 0u64;
    if let Ok(s) = fs::read_to_string("/proc/self/status") {
        for line in s.lines() {
            if let Some(rest) = line.strip_prefix("VmRSS:") {
                vmrss = rest.split_whitespace().next().and_then(|v| v.parse().ok()).unwrap_or(0);
            } else if let Some(rest) = line.strip_prefix("VmHWM:") {
                vmhwm = rest.split_whitespace().next().and_then(|v| v.parse().ok()).unwrap_or(0);
            }
        }
    }
    (vmrss, vmhwm)
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum Arm {
    Original,
    LocalRestricted,
    LocalEndgameSolver,
}

impl Arm {
    fn name(&self) -> &'static str {
        match self {
            Arm::Original => "A_Original",
            Arm::LocalRestricted => "B_LocalRestricted",
            Arm::LocalEndgameSolver => "C_LocalEndgameSolver",
        }
    }
}

fn build_base_formal_cfg(sm: Arc<SpatialValueModel>) -> BeamConfig {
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
    cfg.force_root_pimc = false;
    cfg
}

/// Explicitly decouple true remaining garbage, local planning remaining garbage,
/// cheese refill simulation, endgame_solver/endgame_wide, and PIMC skip conditions.
fn configure_move(ai: &mut FastAI, arm: Arm, true_rem_g: u16, g_vis: u16, bm: u8) -> GameContext {
    let is_true_endgame = true_rem_g > 0 && true_rem_g == g_vis && true_rem_g <= 9;
    match arm {
        Arm::Original => {
            ai.beam_config.simulate_cheese_spawn = true;
            ai.beam_config.endgame_solver = true;
            ai.beam_config.endgame_wide = true;
            ai.beam_config.force_root_pimc = false;
            GameContext {
                garbage_rows: Some(g_vis),
                remaining_garbage: Some(true_rem_g),
                next_bag_mask: Some(bm),
            }
        }
        Arm::LocalRestricted => {
            ai.beam_config.simulate_cheese_spawn = false;
            if is_true_endgame {
                ai.beam_config.endgame_solver = true;
                ai.beam_config.endgame_wide = true;
                ai.beam_config.force_root_pimc = false;
            } else {
                ai.beam_config.endgame_solver = false;
                ai.beam_config.endgame_wide = false;
                ai.beam_config.force_root_pimc = true;
            }
            GameContext {
                garbage_rows: Some(g_vis),
                remaining_garbage: Some(g_vis),
                next_bag_mask: Some(bm),
            }
        }
        Arm::LocalEndgameSolver => {
            ai.beam_config.simulate_cheese_spawn = false;
            ai.beam_config.endgame_solver = true;
            ai.beam_config.endgame_wide = true;
            ai.beam_config.force_root_pimc = false;
            GameContext {
                garbage_rows: Some(g_vis),
                remaining_garbage: Some(g_vis),
                next_bag_mask: Some(bm),
            }
        }
    }
}

#[inline]
fn fp_eq(a: FastPlace, b: FastPlace) -> u8 {
    u8::from(
        a.color_idx == b.color_idx
            && a.norm_i == b.norm_i
            && a.norm_j == b.norm_j
            && (a.tf.2 as u8) == (b.tf.2 as u8)
            && a.did_hold == b.did_hold,
    )
}

#[derive(Default, Clone, Copy)]
struct GvisAgg {
    moves: usize,
    cpu_us: u64,
    nodes: usize,
    s1_nodes: usize,
    pimc_nodes: usize,
    n_eg_win: usize,
    n_eg_crn: usize,
    n_s1_goal: usize,
    n_s1_pimc: usize,
    n_s1_only: usize,
}

impl GvisAgg {
    fn add(&mut self, branch: &str, cpu_us: u64, tot_n: usize, s1_n: usize, pimc_n: usize) {
        self.moves += 1;
        self.cpu_us += cpu_us;
        self.nodes += tot_n;
        self.s1_nodes += s1_n;
        self.pimc_nodes += pimc_n;
        match branch {
            "solve_endgame_ds_win" => self.n_eg_win += 1,
            "solve_endgame_ds_crn" => self.n_eg_crn += 1,
            "s1_goal_only" => self.n_s1_goal += 1,
            "s1_plus_pimc" => self.n_s1_pimc += 1,
            _ => self.n_s1_only += 1,
        }
    }
}

fn run_arm_100l(
    sm: Arc<SpatialValueModel>,
    seed: u64,
    arm: Arm,
    do_match_audit: bool,
    out_rows: &Arc<Mutex<Vec<String>>>,
) {
    let mut st = Stacker::new(Ruleset::jstris_180().into(), BSConfig::jstris_100l(Some(seed)));
    let mut tracker = BagTracker::new();
    let mut ai = FastAI::new(build_base_formal_cfg(Arc::clone(&sm)));
    let mut aux_b = if do_match_audit && arm == Arm::Original {
        Some(FastAI::new(build_base_formal_cfg(Arc::clone(&sm))))
    } else {
        None
    };
    let mut aux_c = if do_match_audit && arm == Arm::Original {
        Some(FastAI::new(build_base_formal_cfg(Arc::clone(&sm))))
    } else {
        None
    };

    let mut by_gvis = [GvisAgg::default(); 11];
    let mut total_agg = GvisAgg::default();
    let t_game_wall = Instant::now();
    let mut game_cpu_us = 0u64;
    let mut ds_tot = 0usize;
    let mut pcs = 0usize;
    let mut match_lines: Vec<String> = Vec::new();

    while ds_tot < 100 && st.current_piece_type().is_some() && pcs < 350 {
        let snap = match st.snapshot() {
            Some(s) => s,
            None => break,
        };
        let bm = tracker.observe(snap.hold, &snap.queue);
        let true_rem_g = 100usize.saturating_sub(ds_tot) as u16;
        let g_vis = st.garbage_rows() as u16;
        let ctx = configure_move(&mut ai, arm, true_rem_g, g_vis, bm);

        let t0_cpu = thread_cpu_us();
        let res = match ai.search_with_ctx(&snap, ctx) {
            Some(r) => r,
            None => break,
        };
        let mv_cpu_us = thread_cpu_us().saturating_sub(t0_cpu);
        let (branch, s1_n, pimc_n) = ai.last_search_stats();

        game_cpu_us += mv_cpu_us;
        let gv_idx = (g_vis as usize).min(10);
        by_gvis[gv_idx].add(branch, mv_cpu_us, res.nodes_evaluated, s1_n, pimc_n);
        total_agg.add(branch, mv_cpu_us, res.nodes_evaluated, s1_n, pimc_n);

        // Matched-state decision agreement audit on Arm A's exact visited states (outside Arm A's CPU clock!)
        if let (Some(ref mut ai_b), Some(ref mut ai_c)) = (&mut aux_b, &mut aux_c) {
            let is_eg = u8::from(true_rem_g > 0 && true_rem_g == g_vis && true_rem_g <= 9);
            let ctx_b = configure_move(ai_b, Arm::LocalRestricted, true_rem_g, g_vis, bm);
            let tb0 = thread_cpu_us();
            let res_b = ai_b.search_with_ctx(&snap, ctx_b);
            let tb_us = thread_cpu_us().saturating_sub(tb0);
            let (br_b, _, _) = ai_b.last_search_stats();

            let ctx_c = configure_move(ai_c, Arm::LocalEndgameSolver, true_rem_g, g_vis, bm);
            let tc0 = thread_cpu_us();
            let res_c = ai_c.search_with_ctx(&snap, ctx_c);
            let tc_us = thread_cpu_us().saturating_sub(tc0);
            let (br_c, _, _) = ai_c.last_search_stats();

            let mb = res_b.as_ref().map_or(0, |rb| fp_eq(res.best_place, rb.best_place));
            let mc = res_c.as_ref().map_or(0, |rc| fp_eq(res.best_place, rc.best_place));
            let mbc = match (res_b.as_ref(), res_c.as_ref()) {
                (Some(rb), Some(rc)) => fp_eq(rb.best_place, rc.best_place),
                _ => 0,
            };
            match_lines.push(format!(
                "MATCH,{},{},{},{},{},{},{},{},{},{:.2},{:.2},{:.2}",
                seed, g_vis, is_eg, mb, mc, mbc, branch, br_b, br_c,
                (mv_cpu_us as f64) / 1000.0, (tb_us as f64) / 1000.0, (tc_us as f64) / 1000.0
            ));
        }

        let mut mv = res.inputs;
        assert_eq!(mv.pop(), Some(Input::HD));
        st.run(mv);
        let (_, ds) = st.hard_drop();
        pcs += 1;
        ds_tot += ds;
    }

    let game_wall_ms = (t_game_wall.elapsed().as_micros() as f64) / 1000.0;
    let game_cpu_ms = (game_cpu_us as f64) / 1000.0;
    let ok = u8::from(ds_tot >= 100);
    let topout = u8::from(ds_tot < 100 && st.current_piece_type().is_none());
    let (vmrss_kb, vmhwm_kb) = read_proc_mem_kb();
    let ms_per_move = if pcs > 0 { game_cpu_ms / (pcs as f64) } else { 0.0 };

    let mut lock = out_rows.lock().unwrap();
    lock.push(format!(
        "GAME,{},{},{},{},{},{:.2},{:.2},{:.2},{},{},{},{},{},{},{},{},{},{}",
        seed, arm.name(), pcs, ok, topout,
        game_cpu_ms, game_wall_ms, ms_per_move,
        total_agg.nodes, total_agg.s1_nodes, total_agg.pimc_nodes,
        total_agg.n_eg_win, total_agg.n_eg_crn, total_agg.n_s1_goal, total_agg.n_s1_pimc, total_agg.n_s1_only,
        vmrss_kb, vmhwm_kb
    ));
    for gv in 0..=10 {
        let g = by_gvis[gv];
        if g.moves > 0 {
            lock.push(format!(
                "GVIS,{},{},{},{},{:.2},{},{},{},{},{},{},{},{}",
                seed, arm.name(), gv, g.moves, (g.cpu_us as f64) / 1000.0,
                g.nodes, g.s1_nodes, g.pimc_nodes,
                g.n_eg_win, g.n_eg_crn, g.n_s1_goal, g.n_s1_pimc, g.n_s1_only
            ));
        }
    }
    for ml in match_lines {
        lock.push(ml);
    }
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let start_idx: usize = args.get(1).and_then(|s| s.parse().ok()).unwrap_or(0);
    let count: usize = args.get(2).and_then(|s| s.parse().ok()).unwrap_or(2);
    let threads: usize = args.get(3).and_then(|s| s.parse().ok()).unwrap_or(2);

    let mut sm = SpatialValueModel::load_from_file(BC4_PATH).expect("load BC-4");
    sm.prepare_fast();
    let sm_arc = Arc::new(sm);

    let all_seeds: Vec<u64> = (0..16u64).map(|i| 430001 + i).collect();
    let end_idx = (start_idx + count).min(all_seeds.len());
    let active_seeds = &all_seeds[start_idx..end_idx];

    let out_rows: Arc<Mutex<Vec<String>>> = Arc::new(Mutex::new(Vec::new()));
    let next_i = std::sync::atomic::AtomicUsize::new(0);

    std::thread::scope(|s| {
        for _ in 0..threads.max(1).min(active_seeds.len().max(1)) {
            let sm_ref = Arc::clone(&sm_arc);
            let out_ref = Arc::clone(&out_rows);
            let ni = &next_i;
            s.spawn(move || loop {
                let idx = ni.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
                if idx >= active_seeds.len() {
                    break;
                }
                let seed = active_seeds[idx];
                // Run matched-state decision agreement audit on 4 evenly spread seeds: 430001, 430003, 430005, 430007
                let do_match = matches!(seed, 430001 | 430003 | 430005 | 430007);
                for &arm in &[Arm::Original, Arm::LocalRestricted, Arm::LocalEndgameSolver] {
                    run_arm_100l(Arc::clone(&sm_ref), seed, arm, do_match, &out_ref);
                }
            });
        }
    });

    println!("HDR_GAME,seed,arm,pieces,ok,topout,cpu_ms,wall_ms,ms_per_move,total_nodes,s1_nodes,pimc_nodes,n_eg_win,n_eg_crn,n_s1_goal,n_s1_pimc,n_s1_only,vmrss_kb,vmhwm_kb");
    println!("HDR_GVIS,seed,arm,g_vis,moves,cpu_ms,nodes,s1_nodes,pimc_nodes,n_eg_win,n_eg_crn,n_s1_goal,n_s1_pimc,n_s1_only");
    println!("HDR_MATCH,seed,g_vis,is_true_endgame,match_B_vs_A,match_C_vs_A,match_B_vs_C,branch_A,branch_B,branch_C,cpu_A_ms,cpu_B_ms,cpu_C_ms");
    let mut rows = out_rows.lock().unwrap();
    rows.sort();
    for r in rows.iter() {
        println!("{}", r);
    }
}
