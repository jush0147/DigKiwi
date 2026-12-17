//! Official Paired Full-100L A/B Benchmark:
//!   Arm A: Pinned BC-4 Baseline (`H=8, B=28, W=16, cvar=25`, `exact_mlp_bound=true`)
//!   Arm B: Time-Neutral Deeper/Wider PIMC (`H=10, B=36, W=16, cvar=25`, `exact_mlp_bound=true`)
//!
//! Uses official `block-stacker` Guideline SRS, `p=5`, 100L Cheese (`min_h=4, max_h=9`).
//! CLI: `wp_h10_ab <seed_start> <count>`

use block_stacker::{Config as BSConfig, Ruleset, Stacker};
use blockfish::{
    ai::{BeamConfig, FastAI, SpatialValueModel},
    Input, StackerExt as _,
};
use std::io::Write;
use std::sync::Arc;
use std::time::Instant;

const PINNED_MODEL_PATH: &str = "models/spatial_bc4.txt";

fn garbage_rows(stacker: &Stacker) -> u16 {
    let mut max_g = 0u16;
    let mut any_g = false;
    for ((r, _), cc) in stacker.matrix() {
        if cc == 'G' {
            any_g = true;
            max_g = max_g.max(r + 1);
        }
    }
    if any_g { max_g } else { 0 }
}

fn build_cfg(sm: Arc<SpatialValueModel>, horizon: usize, width: usize) -> BeamConfig {
    let mut c = BeamConfig::default();
    c.spatial_model = Some(sm);
    c.rollout_top_k = 0;
    c.beam_width = 80;
    c.max_per_root = 16;
    c.bag_det_extend = true;
    c.endgame_solver = true;
    c.simulate_cheese_spawn = true;
    c.spatial_rerank_only = false;
    c.spatial_no_pe_internal = false;
    c.root_pimc_prescreen_worlds = 0;
    c.root_pimc_roots = 32;
    c.root_pimc_fine_roots = 10;
    c.root_pimc_worlds = 16;
    c.root_pimc_horizon = horizon;
    c.root_pimc_width = width;
    c.root_pimc_margin = 500;
    c.root_pimc_weight_pct = 100;
    c.root_pimc_steady_g4 = false;
    c.root_pimc_cvar_pct = 25;
    c.exact_mlp_bound = true;
    c
}

fn play_100l(seed: u64, cfg: BeamConfig) -> (usize, usize, f64) {
    let rules = Ruleset::guideline();
    let mut gcfg = BSConfig::default();
    gcfg.garbage.total_lines = Some(100);
    gcfg.prng_seed = Some(seed);
    let mut st = Stacker::new(rules.into(), gcfg);
    let mut ai = FastAI::new(cfg);

    let t0 = Instant::now();
    let mut ds_total = 0usize;
    let mut pieces = 0usize;

    while ds_total < 100 && st.current_piece_type().is_some() && pieces < 500 {
        let snap = match st.snapshot() {
            Some(s) => s,
            None => break,
        };
        let g_rows = garbage_rows(&st);
        let rem_g = 100usize.saturating_sub(ds_total) as u16;
        let res = match ai.best_move(&snap, Some(g_rows), Some(rem_g)) {
            Some(r) => r,
            None => break,
        };
        let mut inps = res.inputs;
        if inps.pop() != Some(Input::HD) {
            break;
        }
        st.run(inps);
        let (_l, ds) = st.hard_drop();
        pieces += 1;
        ds_total += ds;
    }
    (pieces, ds_total, t0.elapsed().as_secs_f64())
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let seed_start: u64 = args.get(0).and_then(|s| s.parse().ok()).unwrap_or(300001);
    let count: usize = args.get(1).and_then(|s| s.parse().ok()).unwrap_or(2);

    let mut sm = SpatialValueModel::load_from_file(PINNED_MODEL_PATH).expect("load spatial_bc4.txt");
    sm.prepare_fast();
    let sm = Arc::new(sm);

    println!(
        "=== Official Paired 100L A/B: ArmA(H=8,B=28) vs ArmB(H=10,B=36) [exact_mlp_bound=true] seeds {}..={} ===",
        seed_start,
        seed_start + count as u64 - 1
    );
    let _ = std::io::stdout().flush();

    let mut sum_a = 0i64;
    let mut sum_b = 0i64;
    let mut done = 0usize;

    for i in 0..count {
        let seed = seed_start + i as u64;
        let (pa, dsa, ta) = play_100l(seed, build_cfg(sm.clone(), 8, 28));
        let (pb, dsb, tb) = play_100l(seed, build_cfg(sm.clone(), 10, 36));
        let delta = pb as i64 - pa as i64;
        if dsa == 100 && dsb == 100 {
            sum_a += pa as i64;
            sum_b += pb as i64;
            done += 1;
        }
        println!(
            "SEED {} | A_pcs={:3} ds={:3} ({:6.1}s) | B_pcs={:3} ds={:3} ({:6.1}s) | DELTA(B-A)={:+3}",
            seed, pa, dsa, ta, pb, dsb, tb, delta
        );
        let _ = std::io::stdout().flush();
    }

    if done > 0 {
        println!(
            "SUMMARY done={} | mean_A={:.2} | mean_B={:.2} | mean_DELTA={:+.2}",
            done,
            sum_a as f64 / done as f64,
            sum_b as f64 / done as f64,
            (sum_b - sum_a) as f64 / done as f64
        );
    }
}
