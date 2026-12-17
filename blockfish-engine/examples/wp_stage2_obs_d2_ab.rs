//! Stage 2B: Held-out Official Jstris 100L (180°) Paired A/B Validation of
//! 1-Step Observation-Consistent Expectimax Rerank (`root_pimc_obs_d2_top_k = 3`).
//!
//! Environment: `BSConfig::jstris_100l(Some(seed))` + `Ruleset::jstris_180()`.
//! Arms (interleaved order by seed parity to avoid thermal/cache bias):
//!   Arm 0 (`base_nohg`): `BC-4 + H=10, B=36 + #13A + jstris_official_rules + no_hallucinated_goal`
//!   Arm 1 (`obs_d2_k3`): Identical + `root_pimc_obs_d2_top_k = 3` (E_O[min_{a2} E[V | O]])
//!
//! CLI: `wp_stage2_obs_d2_ab <seed_start> <count> <threads>`

use block_stacker::{Config as BSConfig, Ruleset, Stacker};
use blockfish::{
    ai::{fast::color_to_idx, BeamConfig, FastAI, SpatialValueModel},
    Input, StackerExt as _,
};
use std::io::Write;
use std::sync::{Arc, Mutex};
use std::time::Instant;

const BC4_PATH: &str = "models/spatial_bc4.txt";
const O_IDX: u8 = 1;

fn build_cfg(sm: Arc<SpatialValueModel>, obs_d2_top_k: usize) -> BeamConfig {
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
    c.no_hallucinated_goal = true;
    c.root_pimc_obs_d2_top_k = obs_d2_top_k;
    c
}

fn play_100l(seed: u64, sm: Arc<SpatialValueModel>, obs_d2_top_k: usize) -> (usize, usize, usize, f64) {
    let mut st = Stacker::new(Ruleset::jstris_180().into(), BSConfig::jstris_100l(Some(seed)));
    let mut ai = FastAI::new(build_cfg(sm, obs_d2_top_k));

    let t0 = Instant::now();
    let mut ds_total = 0usize;
    let mut pieces = 0usize;
    let mut nono_z = 0usize;

    while ds_total < 100 && st.current_piece_type().is_some() && pieces < 500 {
        let snap = match st.snapshot() { Some(s) => s, None => break };
        let g = st.garbage_rows() as u16;
        let rem_g = 100usize.saturating_sub(ds_total) as u16;
        let res = match ai.best_move(&snap, Some(g), Some(rem_g)) { Some(r) => r, None => break };
        let mut inps = res.inputs;
        let did_hold = inps.first() == Some(&Input::Hold);
        if inps.pop() != Some(Input::HD) { break; }
        let placed_color = if did_hold { snap.hold.unwrap_or(snap.queue[1]) } else { snap.queue[0] };
        let is_o = color_to_idx(placed_color) as u8 == O_IDX;
        st.run(inps);
        let (_l, ds) = st.hard_drop();
        pieces += 1;
        ds_total += ds;
        if !is_o && ds == 0 {
            nono_z += 1;
        }
    }
    (pieces, ds_total, nono_z, t0.elapsed().as_secs_f64())
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let seed_start: u64 = args.get(1).and_then(|s| s.parse().ok()).unwrap_or(390_001);
    let count: usize = args.get(2).and_then(|s| s.parse().ok()).unwrap_or(4);
    let threads: usize = args.get(3).and_then(|s| s.parse().ok()).unwrap_or(4);

    let mut sm = SpatialValueModel::load_from_file(BC4_PATH).expect("load BC-4 model");
    sm.prepare_fast();
    let sm = Arc::new(sm);

    println!("seed,base_pcs,base_ds,base_nono_z,base_sec,obsd2_pcs,obsd2_ds,obsd2_nono_z,obsd2_sec,delta_pcs,delta_nono_z");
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
                if cur >= seeds_c.len() { break; }
                *g += 1;
                cur
            };
            let seed = seeds_c[idx];
            // Interleave arm execution order by seed parity
            let (b_res, o_res) = if seed % 2 == 0 {
                let b = play_100l(seed, sm_c.clone(), 0);
                let o = play_100l(seed, sm_c.clone(), 3);
                (b, o)
            } else {
                let o = play_100l(seed, sm_c.clone(), 3);
                let b = play_100l(seed, sm_c.clone(), 0);
                (b, o)
            };
            let d_pcs = o_res.0 as isize - b_res.0 as isize;
            let d_nz = o_res.2 as isize - b_res.2 as isize;
            let _g = out_c.lock().unwrap();
            println!(
                "{},{},{},{},{:.2},{},{},{},{:.2},{},{}",
                seed, b_res.0, b_res.1, b_res.2, b_res.3,
                o_res.0, o_res.1, o_res.2, o_res.3, d_pcs, d_nz
            );
            let _ = std::io::stdout().flush();
        }));
    }
    for h in handles {
        h.join().unwrap();
    }
}
