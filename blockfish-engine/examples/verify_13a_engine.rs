//! Rigorous Engine-Level Equivalence & Speedup Verification for #13A (`exact_mlp_bound`)
//!
//! Verifies against the frozen DigKiwi BC-4 baseline (`exact_mlp_bound = false`):
//! 1. Paired `FastAI::best_move` check on 30 formal states from `seed 102015`:
//!    - Exact equality of `best_place`, `inputs`, `rating`, AND full `last_top_candidates()`
//!      (piece, norm_i, norm_j, rot, did_hold, rating).
//!    - Exact wall-time speedup on identical hardware & identical states.
//! 2. Full 100L formal game playout of PB `seed 102015` with `exact_mlp_bound = true`:
//!    - Move-by-move verification against frozen `benchmarks/bc4_m5005/seed_102015_pcs_168.replay.json`
//!      (all 168 moves: `inputs`, `did_hold`, `lines_cleared`, `ds_cleared`).

use block_stacker::{Config as BSConfig, Ruleset, Stacker};
use blockfish::{
    ai::{BagTracker, BeamConfig, FastAI, GameContext, SpatialValueModel},
    Input, StackerExt as _,
};
use serde::Deserialize;
use std::fs::File;
use std::io::BufReader;
use std::sync::Arc;
use std::time::Instant;

const PINNED_MODEL_PATH: &str = "models/spatial_bc4.txt";

fn input_name(inp: Input) -> &'static str {
    match inp {
        Input::Left => "Left",
        Input::Right => "Right",
        Input::CW => "CW",
        Input::CCW => "CCW",
        Input::Rot180 => "Rot180",
        Input::SD => "SD",
        Input::HD => "HD",
        Input::Hold => "Hold",
    }
}

fn parse_input(s: &str) -> Input {
    match s {
        "Left" => Input::Left,
        "Right" => Input::Right,
        "CW" => Input::CW,
        "CCW" => Input::CCW,
        "Rot180" => Input::Rot180,
        "SD" => Input::SD,
        "HD" => Input::HD,
        "Hold" => Input::Hold,
        other => panic!("unknown input: {}", other),
    }
}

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

fn build_pinned_cfg(sm: Arc<SpatialValueModel>, exact_mlp_bound: bool) -> BeamConfig {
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
    c.root_pimc_horizon = 8;
    c.root_pimc_width = 28;
    c.root_pimc_margin = 500;
    c.root_pimc_weight_pct = 100;
    c.root_pimc_steady_g4 = false;
    c.root_pimc_cvar_pct = 25;
    c.exact_mlp_bound = exact_mlp_bound;
    c
}

#[derive(Deserialize)]
struct ReplayFile {
    record: ReplayRecord,
    moves: Vec<ReplayMove>,
}
#[derive(Deserialize)]
struct ReplayRecord {
    seed: u64,
    pieces: usize,
}
#[derive(Deserialize)]
struct ReplayMove {
    step: usize,
    inputs: Vec<String>,
    lines_cleared: usize,
    ds_cleared: usize,
}

fn main() {
    let mode = std::env::args().nth(1).unwrap_or_else(|| "paired".to_string());
    let mut sm = SpatialValueModel::load_from_file(PINNED_MODEL_PATH).expect("load spatial_bc4.txt");
    sm.prepare_fast();
    println!(
        "Loaded BC-4: has_mlp={} fast_ready={} active_h1={} active_h2={} fast_r_min_cp={}",
        sm.has_mlp, sm.fast_ready, sm.active_h1, sm.active_h2, sm.fast_r_min_cp
    );
    let sm = Arc::new(sm);

    let rep: ReplayFile = serde_json::from_reader(BufReader::new(
        File::open("benchmarks/bc4_m5005/seed_102015_pcs_168.replay.json").unwrap(),
    ))
    .unwrap();

    if mode == "paired" {
        println!("\n=== Test 1: Paired Formal `FastAI::best_move` Equivalence & Speedup (34 strided moves of seed 102015) ===");
        let rules = Ruleset::guideline();
        let mut gcfg = BSConfig::default();
        gcfg.garbage.total_lines = Some(100);
        gcfg.prng_seed = Some(rep.record.seed);
        let mut st = Stacker::new(rules.into(), gcfg);

        let mut ai_base = FastAI::new(build_pinned_cfg(sm.clone(), false));
        let mut ai_fast = FastAI::new(build_pinned_cfg(sm.clone(), true));
        let mut bt = BagTracker::new();

        let mut ds_total = 0usize;
        let mut checked = 0usize;
        let mut move_mismatches = 0usize;
        let mut cand_list_mismatches = 0usize;
        let mut t_base = 0.0f64;
        let mut t_fast = 0.0f64;

        for (idx, m) in rep.moves.iter().enumerate() {
            let snap = st.snapshot().unwrap();
            let g_rows = garbage_rows(&st);
            let rem_g = 100usize.saturating_sub(ds_total) as u16;
            let bag_mask = bt.observe(snap.hold, &snap.queue);

            if idx % 5 == 0 {
                let ctx = GameContext {
                    garbage_rows: Some(g_rows),
                    remaining_garbage: Some(rem_g),
                    next_bag_mask: Some(bag_mask),
                };
                let tb = Instant::now();
                let rb = ai_base.search_with_ctx(&snap, ctx).unwrap();
                t_base += tb.elapsed().as_secs_f64();
                let top_b = ai_base.last_top_candidates().to_vec();

                let tf = Instant::now();
                let rf = ai_fast.search_with_ctx(&snap, ctx).unwrap();
                t_fast += tf.elapsed().as_secs_f64();
                let top_f = ai_fast.last_top_candidates().to_vec();

                checked += 1;
                if rb.inputs != rf.inputs || rb.rating != rf.rating {
                    move_mismatches += 1;
                    println!(
                        "  [MOVE MISMATCH] step={} base_rating={} fast_rating={} base_inps={:?} fast_inps={:?}",
                        m.step, rb.rating, rf.rating, rb.inputs, rf.inputs
                    );
                }
                if top_b != top_f {
                    cand_list_mismatches += 1;
                    println!(
                        "  [CAND LIST MISMATCH] step={} top_b={:?} top_f={:?}",
                        m.step, &top_b[..top_b.len().min(3)], &top_f[..top_f.len().min(3)]
                    );
                }
            }

            let mut inps: Vec<Input> = m.inputs.iter().map(|s| parse_input(s)).collect();
            assert_eq!(inps.pop(), Some(Input::HD));
            st.run(inps);
            let (_l, ds) = st.hard_drop();
            ds_total += ds;
        }
        println!(
            "  Checked {} moves | move_mismatches={} | full_cand_list_mismatches={}",
            checked, move_mismatches, cand_list_mismatches
        );
        println!(
            "  Formal engine wall time: baseline={:.2}s vs exact_mlp_bound={:.2}s (SPEEDUP={:.2}x)",
            t_base, t_fast, t_base / t_fast.max(1e-9)
        );
    } else if mode == "fullgame" {
        println!("\n=== Test 2: Full 100L Formal Playout of PB seed 102015 (`exact_mlp_bound = true`) ===");
        let rules = Ruleset::guideline();
        let mut gcfg = BSConfig::default();
        gcfg.garbage.total_lines = Some(100);
        gcfg.prng_seed = Some(rep.record.seed);
        let mut st = Stacker::new(rules.into(), gcfg);
        let mut ai_fast = FastAI::new(build_pinned_cfg(sm, true));

        let t0 = Instant::now();
        let mut ds_total = 0usize;
        let mut pieces = 0usize;
        let mut first_diff: Option<usize> = None;
        let mut exact_matches = 0usize;

        while ds_total < 100 && st.current_piece_type().is_some() {
            let snap = st.snapshot().unwrap();
            let g_rows = garbage_rows(&st);
            let rem_g = 100usize.saturating_sub(ds_total) as u16;
            let res = ai_fast.best_move(&snap, Some(g_rows), Some(rem_g)).unwrap();
            let got_names: Vec<String> = res.inputs.iter().map(|&i| input_name(i).to_string()).collect();
            let mut inps = res.inputs;
            assert_eq!(inps.pop(), Some(Input::HD));
            st.run(inps);
            let (l, ds) = st.hard_drop();
            pieces += 1;
            ds_total += ds;

            if let Some(exp) = rep.moves.get(pieces - 1) {
                if exp.inputs == got_names && exp.lines_cleared == l && exp.ds_cleared == ds {
                    exact_matches += 1;
                } else if first_diff.is_none() {
                    first_diff = Some(pieces);
                    println!(
                        "  [DIFF at step {}] expected={:?} got={:?}",
                        pieces, exp.inputs, got_names
                    );
                }
            }
        }
        let dt = t0.elapsed().as_secs_f64();
        println!(
            "  Completed seed 102015: pieces={} (expected {}) | exact_move_matches={}/{} | first_diff={:?} | wall={:.2}s",
            pieces, rep.record.pieces, exact_matches, rep.moves.len(), first_diff, dt
        );
    }
}
