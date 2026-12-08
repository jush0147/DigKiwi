//! Phase 6B: Strict Legal Next-5 Uncensored `FastAI_Formal` Width vs Horizon Scaling Diagnostic
//!
//! Disentangles the two mechanisms exposed by Phase 6A (where shared-root PIMC regressed +4.00/+5.62)
//! by scaling directly INSIDE production `FastAI_Formal` (`beam.rs`, zero shared-beam censoring,
//! exact `cvar=+25`, exact `endgame_solver=true`, strictly legal Next-5) on `430001..=430016`:
//!   - `W1_H10_B72_F14`: Pure width scaling at fixed `H=10` (`beam_width=160, max_per_root=32,
//!                       root_pimc_fine_roots=14, root_pimc_width=72, W=16`)
//!   - `H1_H14_B36_F10`: Pure horizon scaling at fixed `B=36` (`root_pimc_horizon=14, B=36, W=16`)
//!
//! CLI: `wp_phase6b_formal_scale <arm> <seed_start> <n_games> <threads>`

use block_stacker::{Config as BSConfig, Ruleset, Stacker};
use blockfish::{
    ai::{fast::color_to_idx, BagTracker, BeamConfig, FastAI, SpatialValueModel},
    Input, StackerExt as _,
};
use std::sync::{Arc, Mutex};
use std::time::Instant;

const BC4_PATH: &str = "models/spatial_bc4.txt";
const O_IDX: u8 = 1;

fn upper_bound_non_o_7bag(queue: &[u8], hold: Option<u8>, bag_mask: u8, r: u16, w: i32) -> f64 {
    if r == 0 { return 1.0; }
    if w < 0 { return 0.0; }
    let b = (r as usize) + (w as usize);
    let max_q_used = b + usize::from(hold.is_none());
    let mut known_non_o = usize::from(hold.map_or(false, |h| h != O_IDX));
    for &p in queue.iter().take(max_q_used) {
        if p != O_IDX { known_non_o += 1; }
    }
    if known_non_o >= r as usize { return 1.0; }
    let unknown_draws = max_q_used.saturating_sub(queue.len());
    if unknown_draws == 0 { return 0.0; }
    let m = if bag_mask == 0 { 0x7Fu8 } else { bag_mask };
    let cur_bag_rem = m.count_ones() as usize;
    let o_in_cur = usize::from((m & (1u8 << O_IDX)) != 0);
    let (max_unk_non_o, p_lose_one) = if unknown_draws <= cur_bag_rem {
        if o_in_cur == 0 { (unknown_draws, 0.0) }
        else if unknown_draws == cur_bag_rem { (unknown_draws - 1, 0.0) }
        else { (unknown_draws, (unknown_draws as f64) / (cur_bag_rem as f64)) }
    } else {
        let cur_non_o = cur_bag_rem - o_in_cur;
        let rem = unknown_draws - cur_bag_rem;
        let full_bags = rem / 7;
        let tail = rem % 7;
        let det_non_o = cur_non_o + full_bags * 6;
        if tail == 0 { (det_non_o, 0.0) }
        else { (det_non_o + tail, (tail as f64) / 7.0) }
    };
    let best_tot = known_non_o + max_unk_non_o;
    let worst_tot = if p_lose_one > 0.0 { best_tot.saturating_sub(1) } else { best_tot };
    if worst_tot >= r as usize { 1.0 }
    else if best_tot >= r as usize { 1.0 - p_lose_one }
    else { 0.0 }
}

fn build_arm_cfg(arm: &str, sm: Arc<SpatialValueModel>) -> BeamConfig {
    let mut c = BeamConfig::default();
    c.spatial_model = Some(sm);
    c.rollout_top_k = 0;
    c.beam_width = 80;
    c.max_per_root = 16;
    c.bag_det_extend = true;
    c.endgame_solver = true;
    c.simulate_cheese_spawn = true;
    c.jstris_official_rules = true;
    c.root_pimc_prescreen_worlds = 0;
    c.root_pimc_roots = 32;
    c.root_pimc_fine_roots = 10;
    c.root_pimc_worlds = 16;
    c.root_pimc_horizon = 10;
    c.root_pimc_width = 36;
    c.root_pimc_margin = 500;
    c.root_pimc_weight_pct = 100;
    c.root_pimc_cvar_pct = 25;
    c.exact_mlp_bound = true;
    c.no_hallucinated_goal = true;

    match arm {
        "W1_H10_B72_F14" => {
            c.beam_width = 160;
            c.max_per_root = 32;
            c.root_pimc_fine_roots = 14;
            c.root_pimc_width = 72;
        }
        "H1_H14_B36_F10" => {
            c.root_pimc_horizon = 14;
        }
        "H0_H6_B36_F10" => {
            c.root_pimc_horizon = 6;
        }
        "H0_H8_B36_F10" => {
            c.root_pimc_horizon = 8;
        }
        other => panic!("unknown arm: {}", other),
    }
    c
}

fn run_game(arm_name: &str, seed: u64, sm: Arc<SpatialValueModel>) -> String {
    let t0 = Instant::now();
    let mut st = Stacker::new(Ruleset::jstris_180().into(), BSConfig::jstris_100l(Some(seed)));
    let mut tracker = BagTracker::new();
    let mut ai = FastAI::new(build_arm_cfg(arm_name, sm));

    let mut ds_tot = 0usize;
    let mut pcs = 0usize;
    let mut o_locks = 0usize;
    let mut non_o_z = 0usize;
    let mut nds_clears = 0usize;
    let mut rot180 = 0usize;
    let mut max_h = 0usize;
    let mut dead_lock: i32 = -1;
    let mut dead_g: i32 = -1;
    let mut dead_w: i32 = -999;

    while ds_tot < 100 && st.current_piece_type().is_some() && pcs < 260 {
        let snap = match st.snapshot() { Some(s) => s, None => break };
        let mask = tracker.observe(snap.hold, &snap.queue);
        let g_rows = st.garbage_rows() as u16;
        let rem_g = 100usize.saturating_sub(ds_tot) as u16;
        let w = 61i32 - (pcs as i32 - ds_tot as i32);

        if dead_lock < 0 {
            let q_i: Vec<u8> = snap.queue.iter().take(6).map(|&c| color_to_idx(c) as u8).collect();
            let h_i = snap.hold.map(|c| color_to_idx(c) as u8);
            if upper_bound_non_o_7bag(&q_i, h_i, mask, rem_g, w) == 0.0 {
                dead_lock = pcs as i32;
                dead_g = ds_tot as i32;
                dead_w = w;
            }
        }

        let mut mv = match ai.best_move(&snap, Some(g_rows), Some(rem_g)) {
            Some(r) => r.inputs,
            None => break,
        };
        if mv.pop() != Some(Input::HD) { break; }
        let did_hold = mv.first() == Some(&Input::Hold);
        let locked_color = if did_hold {
            snap.hold.unwrap_or_else(|| snap.queue[1])
        } else {
            snap.queue[0]
        };
        let is_o = color_to_idx(locked_color) as u8 == O_IDX;
        let used_180 = mv.iter().any(|&x| x == Input::Rot180);

        st.run(mv);
        let (lines, ds) = st.hard_drop();
        pcs += 1;
        ds_tot += ds;
        if is_o { o_locks += 1; } else if ds == 0 { non_o_z += 1; }
        if lines > ds { nds_clears += lines - ds; }
        if used_180 { rot180 += 1; }
        let h_now = st.matrix().map(|((r, _), _)| (r as usize) + 1).max().unwrap_or(0);
        if h_now > max_h { max_h = h_now; }
    }

    let completed = usize::from(ds_tot >= 100);
    let ms = t0.elapsed().as_millis();
    format!(
        "GAME,{},{},{},{},{},{},{},{},{},{},{},{},{}",
        arm_name, seed, completed, pcs, o_locks, non_o_z, nds_clears, rot180, max_h,
        dead_lock, dead_g, dead_w, ms
    )
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let arm_name = args.get(1).map(|s| s.as_str()).unwrap_or("W1_H10_B72_F14");
    let seed_start: u64 = args.get(2).and_then(|s| s.parse().ok()).unwrap_or(430001);
    let n_games: usize = args.get(3).and_then(|s| s.parse().ok()).unwrap_or(4);
    let threads: usize = args.get(4).and_then(|s| s.parse().ok()).unwrap_or(4);

    let mut sm = SpatialValueModel::load_from_file(BC4_PATH).expect("load BC-4");
    sm.prepare_fast();
    let sm_arc = Arc::new(sm);

    let seeds: Vec<u64> = (0..n_games).map(|i| seed_start + i as u64).collect();
    let results: Arc<Mutex<Vec<String>>> = Arc::new(Mutex::new(Vec::with_capacity(n_games)));
    let next_i = std::sync::atomic::AtomicUsize::new(0);

    std::thread::scope(|s| {
        for _ in 0..threads.max(1).min(n_games.max(1)) {
            let sm_ref = Arc::clone(&sm_arc);
            let seeds_ref = &seeds;
            let res_ref = Arc::clone(&results);
            let ni = &next_i;
            s.spawn(move || {
                loop {
                    let i = ni.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
                    if i >= seeds_ref.len() { break; }
                    let line = run_game(arm_name, seeds_ref[i], Arc::clone(&sm_ref));
                    res_ref.lock().unwrap().push(line);
                }
            });
        }
    });

    println!("TYPE,arm,seed,completed,pieces,o_locks,non_o_z,nds_clears,rot180,max_h,dead_lock,dead_g,dead_w,ms");
    let mut lines = results.lock().unwrap();
    lines.sort();
    for l in lines.iter() {
        println!("{}", l);
    }
}
