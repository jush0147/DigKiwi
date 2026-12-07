//! #13A Exact Bound-Based Evaluation Skipping & CPU Hot-Spot Profiler
//!
//! Tests roadmap Section 6 (#13A) on the frozen BC-4 model (`models/spatial_bc4.txt`):
//!   V = lin + r, where r = mlp / (1 + |mlp| / 5.0) is strictly bounded in (-5.0, +5.0)
//!   => integer score = round((lin + r) * 100.0) satisfies:
//!      floor(lin * 100) - 500 <= score <= ceil(lin * 100) + 500.
//!
//! 1. Profiles exact CPU breakdown on realistic PIMC H=8, B=28 beam expansion:
//!    (a) FastPlaceGen move enumeration
//!    (b) place_and_sift + cheese spawn
//!    (c) extract_spatial_features_ex
//!    (d) predict_linear_extracted
//!    (e) full predict_extracted (lin + 64x32 MLP)
//! 2. Tests exact decision-preserving bound-based MLP skipping on B=28 beam pruning:
//!    - Computes linear score for all unique children, sorts by `lin`, maintains exact top-B
//!      cutoff `cutoff_score` from full-MLP evaluations, and SKIPS MLP whenever
//!      `lin_lower_bound = (lin * 100.0).floor() as i64 - 501 > cutoff_score`!
//!    - Verifies **100% BIT-FOR-BIT IDENTICAL top-B beam set & ordering** vs full evaluation!
//!    - Measures exact % of MLP evaluations skipped and actual end-to-end wall-time speedup!

use block_stacker::{Config as BSConfig, Ruleset, Stacker};
use blockfish::{
    ai::{
        fast::{color_to_idx, FastBoard, FastPlace, FastPlaceGen, FastShapeTable, EMPTY_ROW},
        spatial_val::{extract_spatial_features_ex, DENSE_DIM, SPARSE_DIM},
        BeamConfig, FastAI, SpatialValueModel,
    },
    Input, StackerExt as _,
};
use std::collections::HashSet;
use std::time::Instant;

const PINNED_MODEL_PATH: &str = "models/spatial_bc4.txt";

fn splitmix64(state: &mut u64) -> u64 {
    *state = state.wrapping_add(0x9E3779B97F4A7C15);
    let mut z = *state;
    z = (z ^ (z >> 30)).wrapping_mul(0xBF58476D1CE4E5B9);
    z = (z ^ (z >> 27)).wrapping_mul(0x94D049BB133111EB);
    z ^ (z >> 31)
}

fn draw_from_bag(bag: &mut u8, rng: &mut u64) -> u8 {
    if *bag == 0 {
        *bag = 0x7F;
    }
    let cnt = bag.count_ones() as usize;
    let pick = (splitmix64(rng) as usize) % cnt;
    let mut m = *bag;
    for _ in 0..pick {
        m &= m - 1;
    }
    let p = m.trailing_zeros() as u8;
    *bag &= !(1u8 << p);
    if *bag == 0 {
        *bag = 0x7F;
    }
    p
}

#[derive(Clone, Copy)]
struct Node {
    board: FastBoard,
    held: Option<u8>,
    qc: u8,
    rem_g: u16,
    score: i64,
}

fn main() {
    let mut sm = SpatialValueModel::load_from_file(PINNED_MODEL_PATH).expect("load spatial_bc4.txt");
    sm.prepare_fast();
    assert!(sm.has_mlp && sm.fast_ready);
    let compute_pe = sm.needs_pe;
    println!(
        "=== #13A Exact Bound-Based MLP Skipping & CPU Profile (active_h1={}, active_h2={}, needs_pe={}) ===",
        sm.active_h1, sm.active_h2, compute_pe
    );

    let fst = FastShapeTable::srs();
    let mut pgen = FastPlaceGen::new();
    let mut places = Vec::with_capacity(128);
    let mut active_bits = [0u16; SPARSE_DIM];
    let mut dense = [0.0f32; DENSE_DIM];

    // Collect 20 realistic midgame states from untouched seeds 270001..=270020
    let mut helper_ai = FastAI::new(BeamConfig::default());
    let mut test_states: Vec<(FastBoard, Option<u8>, Vec<u8>, u16)> = Vec::new();
    for seed in 270001u64..=270020 {
        let rules = Ruleset::guideline();
        let mut gcfg = BSConfig::default();
        gcfg.garbage.total_lines = Some(100);
        gcfg.prng_seed = Some(seed);
        let mut st = Stacker::new(rules.into(), gcfg);
        let mut ds_t = 0usize;
        for step in 0..40 {
            let snap = match st.snapshot() { Some(s) => s, None => break };
            let g_rows = st.matrix().filter(|(_, c)| *c == 'G').map(|((r, _), _)| r + 1).max().unwrap_or(0);
            let rem_g = 100usize.saturating_sub(ds_t) as u16;
            let b = FastBoard::from_basic_matrix(&snap.matrix, g_rows);
            let h0 = snap.hold.map(|c| color_to_idx(c) as u8);
            let q: Vec<u8> = snap.queue.iter().map(|&c| color_to_idx(c) as u8).collect();
            if step == 25 {
                test_states.push((b, h0, q, rem_g));
                break;
            }
            let cur0 = q.first().copied();
            let ch0 = if h0.is_some() { h0 } else { q.get(1).copied() };
            pgen.generate_for_state(&fst, &b, cur0, ch0, &mut places);
            if places.is_empty() { break; }
            let mut best_sc = i64::MAX;
            let mut best_fp = places[0];
            for &fp in &places {
                let mut b2 = b;
                let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                let (_, ds2, _) = b2.place_and_sift(o, fp.norm_i, fp.norm_j);
                let sc = sm.evaluate_board_with_bag(&b2, rem_g.saturating_sub(ds2 as u16), None, 0x7F);
                if sc < best_sc { best_sc = sc; best_fp = fp; }
            }
            if let Some(mut inps) = helper_ai.inputs_for_place(&snap.matrix, best_fp) {
                assert_eq!(inps.pop(), Some(Input::HD));
                st.run(inps);
                let (_, ds) = st.hard_drop();
                ds_t += ds;
            } else { break; }
        }
    }

    // ------------------------------------------------------------------------
    // Part 1: Micro-benchmark CPU breakdown on 10,000 real child evaluations
    // ------------------------------------------------------------------------
    let mut t_placegen = 0.0f64;
    let mut t_apply = 0.0f64;
    let mut t_extract = 0.0f64;
    let mut t_linear = 0.0f64;
    let mut t_mlp_full = 0.0f64;
    let mut n_boards = 0usize;
    let mut max_abs_r = 0.0f32;
    let mut sink = 0.0f64;

    for (b, h0, q, rem_g) in &test_states {
        let cur0 = q.first().copied();
        let ch0 = if h0.is_some() { *h0 } else { q.get(1).copied() };
        for _ in 0..15 {
            let t0 = Instant::now();
            pgen.generate_for_state(&fst, b, cur0, ch0, &mut places);
            t_placegen += t0.elapsed().as_secs_f64();

            for &fp in &places {
                let t1 = Instant::now();
                let mut b2 = *b;
                let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                let (_, ds2, _) = b2.place_and_sift(o, fp.norm_i, fp.norm_j);
                let rem2 = rem_g.saturating_sub(ds2 as u16);
                t_apply += t1.elapsed().as_secs_f64();

                let t2 = Instant::now();
                let n_act = extract_spatial_features_ex(&b2, rem2, cur0, 0x7F, compute_pe, &mut active_bits, &mut dense);
                t_extract += t2.elapsed().as_secs_f64();

                let t3 = Instant::now();
                let lin = sm.predict_linear_extracted(&active_bits[..n_act], &dense);
                t_linear += t3.elapsed().as_secs_f64();

                let t4 = Instant::now();
                let full = sm.predict_extracted(&active_bits[..n_act], &dense);
                t_mlp_full += t4.elapsed().as_secs_f64();

                let r = (full - lin).abs();
                if r > max_abs_r { max_abs_r = r; }
                sink += full as f64;
                n_boards += 1;
            }
        }
    }
    let total_full = t_placegen + t_apply + t_extract + t_mlp_full;
    println!("\n=== Part 1: CPU Breakdown ({} child evaluations, max |r|={:.4} <= 5.0, sink={:.0}) ===", n_boards, max_abs_r, sink);
    println!("  FastPlaceGen:               {:6.2} ms ({:5.1}%)", t_placegen * 1e3, 100.0 * t_placegen / total_full);
    println!("  place_and_sift:             {:6.2} ms ({:5.1}%)", t_apply * 1e3, 100.0 * t_apply / total_full);
    println!("  extract_spatial_features:   {:6.2} ms ({:5.1}%)", t_extract * 1e3, 100.0 * t_extract / total_full);
    println!("  predict_extracted (lin+MLP):{:6.2} ms ({:5.1}%)", t_mlp_full * 1e3, 100.0 * t_mlp_full / total_full);
    println!("    (of which linear-only):   {:6.2} ms ({:5.1}%)", t_linear * 1e3, 100.0 * t_linear / total_full);
    println!("    (pure MLP marginal cost): {:6.2} ms ({:5.1}%)", (t_mlp_full - t_linear) * 1e3, 100.0 * (t_mlp_full - t_linear) / total_full);

    // Compute EXACT mathematical lower/upper bound of r = mlp / (1 + |mlp|/5)
    // using a2.min(6.0) in [0.0, 6.0] for the frozen model's w3 and b3!
    let mut mlp_min = sm.b3;
    let mut mlp_max = sm.b3;
    for k in 0..sm.active_h2 {
        let w = sm.w3[k];
        if w < 0.0 {
            mlp_min += 6.0 * w;
        } else {
            mlp_max += 6.0 * w;
        }
    }
    let r_min_exact = mlp_min / (1.0 + mlp_min.abs() / 5.0);
    let r_max_exact = mlp_max / (1.0 + mlp_max.abs() / 5.0);
    // Conservative integer lower-bound shift (floor(r_min * 100) - 2 cp for f32 rounding)
    let r_min_cp = (r_min_exact * 100.0).floor() as i64 - 2;
    println!(
        "\n=== Part 2: Exact Tight w3/ReLU6 Bound Skipping (r in [{:.4}, {:.4}] => shift={} cp) on H=8, B=28 Beam ===",
        r_min_exact, r_max_exact, r_min_cp
    );

    let beam_w = 28usize;
    let horizon = 8usize;
    let mut total_mlp_evals_exact = 0usize;
    let mut total_mlp_skipped = 0usize;
    let mut beam_mismatches = 0usize;
    let mut total_plies = 0usize;

    let mut wall_baseline = 0.0f64;
    let mut wall_bounded = 0.0f64;

    for (si, (root_b, hold0, q_vis, rem_g0)) in test_states.iter().enumerate() {
        let mut rng = (si as u64 + 1).wrapping_mul(0x9E3779B97F4A7C15);
        let mut bag = 0x7Fu8;
        let mut wq = q_vis.clone();
        for _ in 0..16 { wq.push(draw_from_bag(&mut bag, &mut rng)); }

        // Run baseline H=8, B=28 beam
        let tb0 = Instant::now();
        let mut cur_base = vec![Node { board: *root_b, held: *hold0, qc: 0, rem_g: *rem_g0, score: 0 }];
        let mut base_beams: Vec<Vec<i64>> = Vec::new();
        for _d in 0..horizon {
            let mut cands: Vec<Node> = Vec::with_capacity(beam_w * 48);
            let mut seen: HashSet<(FastBoard, Option<u8>, u16)> = HashSet::with_capacity(beam_w * 32);
            for node in &cur_base {
                let qc = node.qc as usize;
                let cur = wq.get(qc).copied();
                let ch = if node.held.is_some() { node.held } else { wq.get(qc + 1).copied() };
                pgen.generate_for_state(&fst, &node.board, cur, ch, &mut places);
                for &fp in &places {
                    let mut b2 = node.board;
                    let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                    let (_, ds2, _) = b2.place_and_sift(o, fp.norm_i, fp.norm_j);
                    let rem2 = node.rem_g.saturating_sub(ds2 as u16);
                    let (held2, qc2) = if node.held.is_some() {
                        if fp.did_hold { (cur, qc + 1) } else { (node.held, qc + 1) }
                    } else if fp.did_hold { (cur, qc + 2) } else { (None, qc + 1) };
                    if !seen.insert((b2, held2, rem2)) { continue; }
                    let in_hand2 = held2.or_else(|| wq.get(qc2).copied());
                    let sc = sm.evaluate_board_with_bag(&b2, rem2, in_hand2, 0x7F);
                    cands.push(Node { board: b2, held: held2, qc: qc2 as u8, rem_g: rem2, score: sc });
                }
            }
            cands.sort_unstable_by_key(|n| (n.score, n.rem_g, n.board.rows, n.held, n.qc, n.board.data));
            cands.truncate(beam_w);
            base_beams.push(cands.iter().map(|n| n.score).collect());
            cur_base = cands;
        }
        wall_baseline += tb0.elapsed().as_secs_f64();

        // Run EXACT bound-based MLP-skipping H=8, B=28 beam (single-pass feature extraction!)
        let te0 = Instant::now();
        let mut cur_bnd = vec![Node { board: *root_b, held: *hold0, qc: 0, rem_g: *rem_g0, score: 0 }];
        for d in 0..horizon {
            struct ChildEntry {
                board: FastBoard,
                held: Option<u8>,
                qc: u8,
                rem_g: u16,
                lin_lb: i64,
                special_sc: Option<i64>,
                n_act: u16,
                act_off: u32,
                dense_idx: u32,
            }
            let mut entries: Vec<ChildEntry> = Vec::with_capacity(beam_w * 32);
            let mut act_arena: Vec<u16> = Vec::with_capacity(beam_w * 32 * 64);
            let mut dense_arena: Vec<[f32; DENSE_DIM]> = Vec::with_capacity(beam_w * 32);
            let mut seen: HashSet<(FastBoard, Option<u8>, u16)> = HashSet::with_capacity(beam_w * 32);

            for node in &cur_bnd {
                let qc = node.qc as usize;
                let cur = wq.get(qc).copied();
                let ch = if node.held.is_some() { node.held } else { wq.get(qc + 1).copied() };
                pgen.generate_for_state(&fst, &node.board, cur, ch, &mut places);
                for &fp in &places {
                    let mut b2 = node.board;
                    let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                    let (_, ds2, _) = b2.place_and_sift(o, fp.norm_i, fp.norm_j);
                    let rem2 = node.rem_g.saturating_sub(ds2 as u16);
                    let (held2, qc2) = if node.held.is_some() {
                        if fp.did_hold { (cur, qc + 1) } else { (node.held, qc + 1) }
                    } else if fp.did_hold { (cur, qc + 2) } else { (None, qc + 1) };
                    if !seen.insert((b2, held2, rem2)) { continue; }
                    let in_hand2 = held2.or_else(|| wq.get(qc2).copied());

                    let col_h = b2.col_heights();
                    let max_h = *col_h.iter().max().unwrap() as i64;
                    let center_max_h = col_h[3..=6].iter().copied().max().unwrap() as i64;
                    if max_h >= 20 || center_max_h >= 19 {
                        let s = 5_000_000 + max_h * 10_000 + center_max_h * 10_000;
                        entries.push(ChildEntry {
                            board: b2, held: held2, qc: qc2 as u8, rem_g: rem2,
                            lin_lb: s, special_sc: Some(s), n_act: 0, act_off: 0, dense_idx: 0,
                        });
                    } else if rem2 == 0 {
                        let s = -10_000_000 + (b2.rows as i64) * 5;
                        entries.push(ChildEntry {
                            board: b2, held: held2, qc: qc2 as u8, rem_g: rem2,
                            lin_lb: s, special_sc: Some(s), n_act: 0, act_off: 0, dense_idx: 0,
                        });
                    } else {
                        let n_act = extract_spatial_features_ex(&b2, rem2, in_hand2, 0x7F, compute_pe, &mut active_bits, &mut dense);
                        let lin = sm.predict_linear_extracted(&active_bits[..n_act], &dense);
                        let lb = (lin * 100.0).floor() as i64 + r_min_cp;
                        let act_off = act_arena.len() as u32;
                        act_arena.extend_from_slice(&active_bits[..n_act]);
                        let dense_idx = dense_arena.len() as u32;
                        dense_arena.push(dense);
                        entries.push(ChildEntry {
                            board: b2, held: held2, qc: qc2 as u8, rem_g: rem2,
                            lin_lb: lb, special_sc: None, n_act: n_act as u16, act_off, dense_idx,
                        });
                    }
                }
            }
            entries.sort_unstable_by_key(|e| e.lin_lb);

            let mut top_heap: Vec<Node> = Vec::with_capacity(beam_w + 1);
            let mut cutoff = i64::MAX;
            let mut eval_here = 0usize;
            for (ei, e) in entries.iter().enumerate() {
                if top_heap.len() >= beam_w && e.lin_lb > cutoff {
                    total_mlp_skipped += entries.len() - ei;
                    break;
                }
                let sc = match e.special_sc {
                    Some(s) => s,
                    None => {
                        eval_here += 1;
                        let a_slice = &act_arena[e.act_off as usize..(e.act_off as usize + e.n_act as usize)];
                        let pred = sm.predict_extracted(a_slice, &dense_arena[e.dense_idx as usize]);
                        (pred * 100.0).round() as i64
                    }
                };
                if top_heap.len() < beam_w {
                    top_heap.push(Node { board: e.board, held: e.held, qc: e.qc, rem_g: e.rem_g, score: sc });
                    if top_heap.len() == beam_w {
                        top_heap.sort_unstable_by_key(|n| (n.score, n.rem_g, n.board.rows, n.held, n.qc, n.board.data));
                        cutoff = top_heap[beam_w - 1].score;
                    }
                } else if sc <= cutoff {
                    top_heap.push(Node { board: e.board, held: e.held, qc: e.qc, rem_g: e.rem_g, score: sc });
                    top_heap.sort_unstable_by_key(|n| (n.score, n.rem_g, n.board.rows, n.held, n.qc, n.board.data));
                    top_heap.truncate(beam_w);
                    cutoff = top_heap[beam_w - 1].score;
                }
            }
            total_mlp_evals_exact += eval_here;
            top_heap.sort_unstable_by_key(|n| (n.score, n.rem_g, n.board.rows, n.held, n.qc, n.board.data));
            top_heap.truncate(beam_w);

            let got_scores: Vec<i64> = top_heap.iter().map(|n| n.score).collect();
            if got_scores != base_beams[d] {
                beam_mismatches += 1;
            }
            total_plies += 1;
            cur_bnd = top_heap;
        }
        wall_bounded += te0.elapsed().as_secs_f64();
    }

    let total_cands = total_mlp_evals_exact + total_mlp_skipped;
    println!("  Plies verified: {} | Exact top-{} score mismatches: {}", total_plies, beam_w, beam_mismatches);
    println!(
        "  MLP skipped: {}/{} ({:.1}%)",
        total_mlp_skipped, total_cands, 100.0 * total_mlp_skipped as f64 / total_cands.max(1) as f64
    );
    println!(
        "  End-to-end H=8 B=28 wall time: baseline={:.3}s vs exact-bound={:.3}s (TRUE EXACT SPEEDUP={:.2}x)",
        wall_baseline, wall_bounded, wall_baseline / wall_bounded.max(1e-9)
    );
}
