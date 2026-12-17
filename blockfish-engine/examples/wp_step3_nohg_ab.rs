//! Held-out Official Jstris 100L Paired A/B Validation for `no_hallucinated_goal` bugfix.
//!
//! Environment: Full Official Jstris 100L (`BSConfig::jstris_100l`, `Ruleset::jstris_180()`).
//! Arms (paired on identical untouched seeds):
//!   Arm 0 (`bc4_base`): Frozen BC-4 + H=10, B=36 + #13A + jstris_official_rules=true (`no_hallucinated_goal=false`)
//!   Arm 1 (`bc4_nohg`): Identical BC-4 + H=10, B=36 + #13A + jstris_official_rules=true (`no_hallucinated_goal=true`)
//!
//! Also logs exact natural trigger frequency of:
//!   - `turns_r_gt_g_le8`: turns with `rem_g <= 8 && rem_g > G`
//!   - `halluc_bg_turns`:  turns in Arm 0 where `rem_g > G && rating <= -25_000_000` (Part A: Stage-1 `best_goal` skips PIMC)
//!   - `halluc_s1_turns`:  turns in Arm 1 where `rem_g > G && rating <= -5_000_000`  (Part B: Stage-1 `-10M` win bypassed margin)
//!
//! CLI: `wp_step3_nohg_ab <seed_start> <count> <threads>`

use block_stacker::{Config as BSConfig, Ruleset, Stacker};
use blockfish::{
    ai::{BeamConfig, FastAI, SpatialValueModel},
    Input, StackerExt as _,
};
use std::io::Write;
use std::sync::{Arc, Mutex};
use std::time::Instant;

const BC4_PATH: &str = "models/spatial_bc4.txt";

fn build_cfg(sm: Arc<SpatialValueModel>, no_hallucinated_goal: bool) -> BeamConfig {
    let mut c = BeamConfig::default();
    c.spatial_model = Some(sm);
    c.rollout_top_k = 0;
    c.beam_width = 80;
    c.max_per_root = 16;
    c.bag_det_extend = true;
    c.endgame_solver = true;
    c.simulate_cheese_spawn = true;
    c.jstris_official_rules = true;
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
    c.no_hallucinated_goal = no_hallucinated_goal;
    c
}

struct GameStats {
    pieces: usize,
    ds_total: usize,
    sec: f64,
    turns_r_gt_g_le8: usize,
    turns_r4_g3: usize,
    halluc_bg_turns: usize,
    halluc_s1_turns: usize,
    first_halluc_rem_g: u16,
}

fn play_100l(seed: u64, sm: Arc<SpatialValueModel>, no_hg: bool) -> GameStats {
    let rules = Ruleset::jstris_180();
    let gcfg = BSConfig::jstris_100l(Some(seed));
    let mut st = Stacker::new(rules.into(), gcfg);
    let mut ai = FastAI::new(build_cfg(sm, no_hg));

    let t0 = Instant::now();
    let mut ds_total = 0usize;
    let mut pieces = 0usize;
    let mut turns_r_gt_g_le8 = 0usize;
    let mut turns_r4_g3 = 0usize;
    let mut halluc_bg_turns = 0usize;
    let mut halluc_s1_turns = 0usize;
    let mut first_halluc_rem_g = 0u16;

    while ds_total < 100 && st.current_piece_type().is_some() && pieces < 500 {
        let snap = match st.snapshot() {
            Some(s) => s,
            None => break,
        };
        let g = st.garbage_rows() as u16;
        let rem_g = 100usize.saturating_sub(ds_total) as u16;
        if rem_g <= 8 && rem_g > g {
            turns_r_gt_g_le8 += 1;
        }
        if rem_g == 4 && g == 3 {
            turns_r4_g3 += 1;
        }
        let res = match ai.best_move(&snap, Some(g), Some(rem_g)) {
            Some(r) => r,
            None => break,
        };
        if rem_g > g && res.rating <= -25_000_000 {
            halluc_bg_turns += 1;
            if first_halluc_rem_g == 0 {
                first_halluc_rem_g = rem_g;
            }
        } else if rem_g > g && res.rating <= -5_000_000 {
            halluc_s1_turns += 1;
            if first_halluc_rem_g == 0 {
                first_halluc_rem_g = rem_g;
            }
        }
        let mut inps = res.inputs;
        if inps.pop() != Some(Input::HD) {
            break;
        }
        st.run(inps);
        let (_l, ds) = st.hard_drop();
        pieces += 1;
        ds_total += ds;
    }

    GameStats {
        pieces,
        ds_total,
        sec: t0.elapsed().as_secs_f64(),
        turns_r_gt_g_le8,
        turns_r4_g3,
        halluc_bg_turns,
        halluc_s1_turns,
        first_halluc_rem_g,
    }
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let seed_start: u64 = args.get(1).and_then(|s| s.parse().ok()).unwrap_or(360_001);
    let count: usize = args.get(2).and_then(|s| s.parse().ok()).unwrap_or(4);
    let threads: usize = args.get(3).and_then(|s| s.parse().ok()).unwrap_or(4);

    let mut sm = SpatialValueModel::load_from_file(BC4_PATH).expect("load BC-4 model");
    sm.prepare_fast();
    let sm = Arc::new(sm);

    println!(
        "seed,base_pcs,base_ds,base_sec,nohg_pcs,nohg_ds,nohg_sec,delta_pcs,r_gt_g_le8,r4_g3,base_halluc_bg,nohg_halluc_s1,first_halluc_rem_g"
    );
    let _ = std::io::stdout().flush();

    let seeds: Vec<u64> = (0..count).map(|i| seed_start + i as u64).collect();
    let next_idx = Arc::new(Mutex::new(0usize));
    let out_lock = Arc::new(Mutex::new(()));

    let mut handles = Vec::new();
    for _ in 0..threads.min(count).max(1) {
        let sm_c = sm.clone();
        let seeds_c = seeds.clone();
        let next_c = next_idx.clone();
        let out_c = out_lock.clone();
        handles.push(std::thread::spawn(move || loop {
            let idx = {
                let mut g = next_c.lock().unwrap();
                let cur = *g;
                if cur >= seeds_c.len() {
                    break;
                }
                *g += 1;
                cur
            };
            let seed = seeds_c[idx];
            let s_base = play_100l(seed, sm_c.clone(), false);
            let s_nohg = play_100l(seed, sm_c.clone(), true);
            let delta = s_nohg.pieces as isize - s_base.pieces as isize;
            let _g = out_c.lock().unwrap();
            println!(
                "{},{},{},{:.2},{},{},{:.2},{},{},{},{},{},{}",
                seed,
                s_base.pieces,
                s_base.ds_total,
                s_base.sec,
                s_nohg.pieces,
                s_nohg.ds_total,
                s_nohg.sec,
                delta,
                s_base.turns_r_gt_g_le8,
                s_base.turns_r4_g3,
                s_base.halluc_bg_turns,
                s_nohg.halluc_s1_turns,
                s_base.first_halluc_rem_g,
            );
            let _ = std::io::stdout().flush();
        }));
    }
    for h in handles {
        h.join().unwrap();
    }
}
