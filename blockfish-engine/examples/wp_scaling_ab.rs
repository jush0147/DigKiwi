//! Official 3-Arm Paired Full-100L Scaling Law Benchmark (all with #13A exact_mlp_bound=true):
//!   Arm A: H=10, B=36, W=16 (new ~1.0x time-neutral champion)
//!   Arm B: H=12, B=44, W=16 (deeper horizon + wider beam)
//!   Arm C: H=10, B=36, W=24 (more PIMC worlds — isolates depth H vs world count W)
//!
//! Uses official `block-stacker` Guideline SRS, `p=5`, 100L Cheese (`min_h=4, max_h=9`).
//! CLI: `wp_scaling_ab <seed_start> <count>`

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

fn build_cfg(sm: Arc<SpatialValueModel>, horizon: usize, width: usize, worlds: usize) -> BeamConfig {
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
    c.root_pimc_worlds = worlds;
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
    let seed_start: u64 = args.get(0).and_then(|s| s.parse().ok()).unwrap_or(300041);
    let count: usize = args.get(1).and_then(|s| s.parse().ok()).unwrap_or(2);

    let mut sm = SpatialValueModel::load_from_file(PINNED_MODEL_PATH).expect("load spatial_bc4.txt");
    sm.prepare_fast();
    let sm = Arc::new(sm);

    println!(
        "=== Official 3-Arm 100L Scaling Law: A(H10,B36,W16) vs B(H12,B44,W16) vs C(H10,B36,W24) seeds {}..={} ===",
        seed_start,
        seed_start + count as u64 - 1
    );
    let _ = std::io::stdout().flush();

    for i in 0..count {
        let seed = seed_start + i as u64;
        let (pa, dsa, ta) = play_100l(seed, build_cfg(sm.clone(), 10, 36, 16));
        let (pb, dsb, tb) = play_100l(seed, build_cfg(sm.clone(), 12, 44, 16));
        let (pc, dsc, tc) = play_100l(seed, build_cfg(sm.clone(), 10, 36, 24));
        println!(
            "SEED {} | A={:3}({:3},{:5.1}s) | B={:3}({:3},{:5.1}s) dB={:+3} | C={:3}({:3},{:5.1}s) dC={:+3}",
            seed, pa, dsa, ta, pb, dsb, tb, pb as i64 - pa as i64, pc, dsc, tc, pc as i64 - pa as i64
        );
        let _ = std::io::stdout().flush();
    }
}
