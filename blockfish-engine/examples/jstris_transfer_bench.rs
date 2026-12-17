//! Official Jstris 100L Cheese Race Transfer Benchmark (4-Arm Paired Evaluation):
//!
//! Environment: `BSConfig::jstris_100l(Some(seed))` (Official Jstris §2.1 refill +
//! §2.2 rounded hole kernel + §2.3 first-bag SZ/ZS rejection + independent RNGs),
//! `Ruleset::guideline()` (90° SRS action subset).
//!
//! Arms evaluated on identical seeds:
//!   Arm 0 (`legacy_bc4_h8`):  BC-4, H=8,  B=28, #13A, jstris_official_rules=false
//!   Arm 1 (`jstris_bc4_h8`):  BC-4, H=8,  B=28, #13A, jstris_official_rules=true
//!   Arm 2 (`jstris_bc4_h10`): BC-4, H=10, B=36, #13A, jstris_official_rules=true
//!   Arm 3 (`jstris_bc5r_h10`): BC-5-rank, H=10, B=36, #13A, jstris_official_rules=true
//!
//! CLI: `jstris_transfer_bench <seed_start> <count> <threads>`

use block_stacker::{Config as BSConfig, Ruleset, Stacker};
use blockfish::{
    ai::{BeamConfig, FastAI, SpatialValueModel},
    Input, StackerExt as _,
};
use std::io::Write;
use std::sync::{Arc, Mutex};
use std::time::Instant;

const BC4_PATH: &str = "models/spatial_bc4.txt";
const BC5R_PATH: &str = "models/spatial_bc5_rank.txt";

#[derive(Clone, Copy)]
struct ArmSpec {
    idx: usize,
    name: &'static str,
    use_bc5: bool,
    horizon: usize,
    width: usize,
    jstris_rules: bool,
}

const ARMS: [ArmSpec; 4] = [
    ArmSpec {
        idx: 0,
        name: "legacy_bc4_h8",
        use_bc5: false,
        horizon: 8,
        width: 28,
        jstris_rules: false,
    },
    ArmSpec {
        idx: 1,
        name: "jstris_bc4_h8",
        use_bc5: false,
        horizon: 8,
        width: 28,
        jstris_rules: true,
    },
    ArmSpec {
        idx: 2,
        name: "jstris_bc4_h10",
        use_bc5: false,
        horizon: 10,
        width: 36,
        jstris_rules: true,
    },
    ArmSpec {
        idx: 3,
        name: "jstris_bc5r_h10",
        use_bc5: true,
        horizon: 10,
        width: 36,
        jstris_rules: true,
    },
];

fn build_cfg(sm: Arc<SpatialValueModel>, arm: ArmSpec) -> BeamConfig {
    let mut c = BeamConfig::default();
    c.spatial_model = Some(sm);
    c.rollout_top_k = 0;
    c.beam_width = 80;
    c.max_per_root = 16;
    c.bag_det_extend = true;
    c.endgame_solver = true;
    c.simulate_cheese_spawn = true;
    c.jstris_official_rules = arm.jstris_rules;
    c.spatial_rerank_only = false;
    c.spatial_no_pe_internal = false;
    c.root_pimc_prescreen_worlds = 0;
    c.root_pimc_roots = 32;
    c.root_pimc_fine_roots = 10;
    c.root_pimc_worlds = 16;
    c.root_pimc_horizon = arm.horizon;
    c.root_pimc_width = arm.width;
    c.root_pimc_margin = 500;
    c.root_pimc_weight_pct = 100;
    c.root_pimc_steady_g4 = false;
    c.root_pimc_cvar_pct = 25;
    c.exact_mlp_bound = true;
    c
}

fn play_jstris_100l(seed: u64, sm: Arc<SpatialValueModel>, arm: ArmSpec) -> (usize, usize, f64) {
    let rules = Ruleset::guideline();
    let gcfg = BSConfig::jstris_100l(Some(seed));
    let mut st = Stacker::new(rules.into(), gcfg);
    let mut ai = FastAI::new(build_cfg(sm, arm));

    let t0 = Instant::now();
    let mut ds_total = 0usize;
    let mut pieces = 0usize;

    while ds_total < 100 && st.current_piece_type().is_some() && pieces < 500 {
        let snap = match st.snapshot() {
            Some(s) => s,
            None => break,
        };
        let g_rows = st.garbage_rows() as u16;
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
    let seed_start: u64 = args.get(0).and_then(|s| s.parse().ok()).unwrap_or(310001);
    let count: usize = args.get(1).and_then(|s| s.parse().ok()).unwrap_or(2);
    let threads: usize = args.get(2).and_then(|s| s.parse().ok()).unwrap_or(4).max(1);

    let mut sm_bc4 = SpatialValueModel::load_from_file(BC4_PATH).expect("load bc4");
    sm_bc4.prepare_fast();
    let sm_bc4 = Arc::new(sm_bc4);

    let mut sm_bc5r = SpatialValueModel::load_from_file(BC5R_PATH).expect("load bc5_rank");
    sm_bc5r.prepare_fast();
    let sm_bc5r = Arc::new(sm_bc5r);

    println!(
        "=== Official Jstris 100L Transfer Benchmark (4 Arms) seeds {}..={} (threads={}) ===",
        seed_start,
        seed_start + count as u64 - 1,
        threads
    );
    let _ = std::io::stdout().flush();

    let mut tasks: Vec<(u64, ArmSpec)> = Vec::with_capacity(count * ARMS.len());
    for i in 0..count {
        let seed = seed_start + i as u64;
        for &arm in &ARMS {
            tasks.push((seed, arm));
        }
    }

    let next_idx = Arc::new(Mutex::new(0usize));
    let out_lock = Arc::new(Mutex::new(()));
    let tasks = Arc::new(tasks);

    std::thread::scope(|s| {
        for _ in 0..threads {
            let sm_bc4 = sm_bc4.clone();
            let sm_bc5r = sm_bc5r.clone();
            let next_idx = next_idx.clone();
            let out_lock = out_lock.clone();
            let tasks = tasks.clone();
            s.spawn(move || loop {
                let idx = {
                    let mut g = next_idx.lock().unwrap();
                    if *g >= tasks.len() {
                        break;
                    }
                    let v = *g;
                    *g += 1;
                    v
                };
                let (seed, arm) = tasks[idx];
                let sm = if arm.use_bc5 {
                    sm_bc5r.clone()
                } else {
                    sm_bc4.clone()
                };
                let (pcs, ds, secs) = play_jstris_100l(seed, sm, arm);
                let _g = out_lock.lock().unwrap();
                println!(
                    "ROW,{},{},{},{},{},{:.2}",
                    seed, arm.idx, arm.name, pcs, ds, secs
                );
                let _ = std::io::stdout().flush();
            });
        }
    });
}
