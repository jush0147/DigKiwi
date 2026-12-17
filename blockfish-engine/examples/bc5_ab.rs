//! Official Paired Full-100L Model A/B Evaluator (Multi-Threaded per Shard):
//!   Arm A: Pinned `models/spatial_bc4.txt` (`H=10, B=36, W=16, exact_mlp_bound=true`)
//!   Arm B: Candidate BC-5 model (`<cand_model_path>`, `H=10, B=36, W=16, exact_mlp_bound=true`)
//!
//! Uses official `block-stacker` Guideline SRS, `p=5`, 100L Cheese (`min_h=4, max_h=9`).
//! CLI: `bc5_ab <cand_model_path> <seed_start> <count> <threads>`

use block_stacker::{Config as BSConfig, Ruleset, Stacker};
use blockfish::{
    ai::{BeamConfig, FastAI, SpatialValueModel},
    Input, StackerExt as _,
};
use std::io::Write;
use std::sync::{Arc, Mutex};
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

fn build_cfg(sm: Arc<SpatialValueModel>) -> BeamConfig {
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
    c.root_pimc_horizon = 10;
    c.root_pimc_width = 36;
    c.root_pimc_margin = 500;
    c.root_pimc_weight_pct = 100;
    c.root_pimc_steady_g4 = false;
    c.root_pimc_cvar_pct = 25;
    c.exact_mlp_bound = true;
    c
}

fn play_100l(seed: u64, sm: Arc<SpatialValueModel>) -> (usize, usize, f64) {
    let rules = Ruleset::guideline();
    let mut gcfg = BSConfig::default();
    gcfg.garbage.total_lines = Some(100);
    gcfg.prng_seed = Some(seed);
    let mut st = Stacker::new(rules.into(), gcfg);
    let mut ai = FastAI::new(build_cfg(sm));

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
    let cand_path = args.get(0).map(|s| s.as_str()).expect("usage: bc5_ab <cand_model> <seed_start> <count> <threads>");
    let seed_start: u64 = args.get(1).and_then(|s| s.parse().ok()).unwrap_or(300101);
    let count: usize = args.get(2).and_then(|s| s.parse().ok()).unwrap_or(4);
    let threads: usize = args.get(3).and_then(|s| s.parse().ok()).unwrap_or(4).max(1);

    let mut sm_a = SpatialValueModel::load_from_file(PINNED_MODEL_PATH).expect("load bc4");
    sm_a.prepare_fast();
    let sm_a = Arc::new(sm_a);

    let mut sm_b = SpatialValueModel::load_from_file(cand_path).expect("load cand model");
    sm_b.prepare_fast();
    let sm_b = Arc::new(sm_b);

    println!(
        "=== Official Paired 100L Model A/B: BC-4 vs {} (H=10,B=36,#13A) seeds {}..={} (threads={}) ===",
        cand_path, seed_start, seed_start + count as u64 - 1, threads
    );
    let _ = std::io::stdout().flush();

    let next_idx = Arc::new(Mutex::new(0usize));
    let out_lock = Arc::new(Mutex::new(()));

    std::thread::scope(|s| {
        for _ in 0..threads {
            let sm_a = sm_a.clone();
            let sm_b = sm_b.clone();
            let next_idx = next_idx.clone();
            let out_lock = out_lock.clone();
            s.spawn(move || loop {
                let idx = {
                    let mut g = next_idx.lock().unwrap();
                    if *g >= count { break; }
                    let v = *g;
                    *g += 1;
                    v
                };
                let seed = seed_start + idx as u64;
                let (pa, dsa, ta) = play_100l(seed, sm_a.clone());
                let (pb, dsb, tb) = play_100l(seed, sm_b.clone());
                let _g = out_lock.lock().unwrap();
                println!(
                    "SEED {} | A_pcs={:3} ds={:3} ({:5.1}s) | B_pcs={:3} ds={:3} ({:5.1}s) | DELTA(B-A)={:+3}",
                    seed, pa, dsa, ta, pb, dsb, tb, pb as i64 - pa as i64
                );
                let _ = std::io::stdout().flush();
            });
        }
    });
}
