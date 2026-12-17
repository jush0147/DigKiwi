//! WP4B (#6): Isolated Representation Audit — Deeper Legally Visible Garbage Holes (`h4..h9`)
//!
//! Directly tests the WP4B mechanism gate before any model retraining:
//! 1. Verifies exact bit-for-bit input aliasing in `extract_spatial_features_ex` when `h5..h9` change
//!    while `stack`, `h1..h4` remain identical.
//! 2. Audits all 328 Guideline-reachable moves of the external WR bot replays (`out_1` 162 pcs, `out_2` 167 pcs):
//!    - Prevalence of `g >= 5` (where `h5..h9` are legally visible on screen)
//!    - On `O-piece` and `Open-h1 DS==0` moves where BC-4 Stage-1 disagrees with the external WR bot,
//!      measures whether the WR bot avoids covering `h4..h9` significantly more often than BC-4!
//! 3. Controlled Input-Aliasing Regret Experiment on untouched natural states (`g >= 7`):
//!    - Takes real states with `g >= 7`, creates paired counterfactuals `(A, B)` with IDENTICAL stack & `h1..h4`
//!      (so BC-4 produces BIT-FOR-BIT identical features and scores!) but swapped/varied legal `h5..h9` holes.
//!    - Evaluates candidate root actions under `M=64` CRN legal Next-5 continuations on both `A` and `B`
//!      to measure the EXACT action regret attributable purely to `h5..h9` blindness!

use block_stacker::{Config as BSConfig, Ruleset, Stacker};
use blockfish::{
    ai::{
        fast::{color_to_idx, FastBoard, FastPlace, FastPlaceGen, FastShapeTable, EMPTY_ROW},
        spatial_val::{extract_spatial_features_ex, DENSE_DIM, SPARSE_DIM},
        BagTracker, BeamConfig, FastAI, GameContext, Snapshot, SpatialValueModel,
    },
    BasicMatrix, Color, Input, StackerExt as _,
};
use serde::Deserialize;
use std::convert::TryInto;
use std::fs::File;
use std::io::BufReader;
use std::sync::Arc;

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

fn parse_color(s: &str) -> Color {
    s.chars().next().unwrap().try_into().unwrap()
}

fn ascii_to_fast_board(rows: &[String], g_rows: u16) -> FastBoard {
    let mut b = FastBoard::empty();
    let h = rows.len();
    let mut max_r = 0usize;
    for (idx, line) in rows.iter().enumerate() {
        let r = h - 1 - idx;
        if r >= 32 {
            continue;
        }
        let mut bits = EMPTY_ROW;
        let mut any = false;
        for (c, ch) in line.chars().enumerate() {
            if c < 10 && ch != '.' {
                bits |= 1u16 << c;
                any = true;
            }
        }
        if any {
            b.data[r] = bits;
            max_r = max_r.max(r + 1);
        }
    }
    b.rows = max_r.max(g_rows as usize) as u8;
    b.garbage_rows = g_rows as u8;
    b
}

fn ascii_to_basic_matrix(rows: &[String]) -> BasicMatrix {
    let mut mat = BasicMatrix::with_cols(10);
    let h = rows.len();
    for (idx, line) in rows.iter().enumerate() {
        let r = h - 1 - idx;
        for (c, ch) in line.chars().enumerate() {
            if c < 10 && ch != '.' {
                mat.set((r as u16, c as u16));
            }
        }
    }
    mat
}

fn boards_equal(a: &FastBoard, b: &FastBoard) -> bool {
    let n = a.rows.max(b.rows) as usize;
    for r in 0..n {
        if (a.row(r) & 0x3FF) != (b.row(r) & 0x3FF) {
            return false;
        }
    }
    true
}

/// Count total blocks directly covering garbage holes `h_from..=h_to` (1-indexed from top garbage row).
fn blocks_over_holes_range(b: &FastBoard, h_from: usize, h_to: usize) -> usize {
    let g = b.garbage_rows as usize;
    let n = b.rows as usize;
    let mut total = 0usize;
    for hk in h_from..=h_to {
        if hk > g {
            break;
        }
        let col = (!b.data[g - hk] & 0x3FF).trailing_zeros() as usize;
        if col < 10 {
            for r in g..n {
                if ((b.data[r] >> col) & 1) != 0 {
                    total += 1;
                }
            }
        }
    }
    total
}

#[derive(Deserialize)]
struct ObsStart {
    active_piece: String,
    hold_piece: Option<String>,
    visible_previews: Vec<String>,
    board_ascii: Vec<String>,
}

#[derive(Deserialize)]
struct ExpertPlacement {
    observable_at_turn_start: ObsStart,
    hold_used: bool,
    lines_cleared: usize,
    garbage_lines_cleared_on_turn: usize,
    garbage_height_before_lock: u16,
    garbage_height_after_clear: u16,
    lines_remaining_before: u16,
    board_after_clear_before_garbage_ascii: Vec<String>,
}

fn make_s1_config(sm: Arc<SpatialValueModel>) -> BeamConfig {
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
    c.root_pimc_worlds = 0;
    c
}

/// Fast legal Next-5 1-ply BC-4 continuation rollout (strictly p=5).
fn rollout_legal_1ply(
    fst: &FastShapeTable,
    sm: &SpatialValueModel,
    pgen: &mut FastPlaceGen,
    places: &mut Vec<FastPlace>,
    mut board: FastBoard,
    mut held: Option<u8>,
    mut rem_g: u16,
    full_q: &[u8],
    mut qc: usize,
    holes: &[u16],
    mut hc: usize,
    max_locks: usize,
) -> usize {
    if rem_g == 0 {
        return 0;
    }
    for step in 1..=max_locks {
        let cur = match full_q.get(qc).copied() {
            Some(c) => c,
            None => return max_locks + 10,
        };
        if fst.shapes[cur as usize].intersects(&board, 20, 4, 0) {
            return max_locks + 10;
        }
        let c_h = if held.is_some() { held } else { full_q.get(qc + 1).copied() };
        pgen.generate_for_state(fst, &board, Some(cur), c_h, places);
        if places.is_empty() {
            return max_locks + 10;
        }
        let vis_end = (qc + 6).min(full_q.len());
        let vis_q = &full_q[qc..vis_end];

        let mut best_sc = i64::MAX;
        let mut best_b = board;
        let mut best_l = 0u8;
        let mut best_rem = rem_g;
        let mut best_held = held;
        let mut best_qc = qc;

        for &fp in places.iter() {
            let mut b2 = board;
            let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
            let (l2, ds2, _) = b2.place_and_sift(o, fp.norm_i, fp.norm_j);
            let rem2 = rem_g.saturating_sub(ds2 as u16);
            let (held2, rel_qc2) = if held.is_some() {
                if fp.did_hold { (Some(cur), 1.min(vis_q.len())) } else { (held, 1.min(vis_q.len())) }
            } else if fp.did_hold {
                (Some(cur), 2.min(vis_q.len()))
            } else {
                (None, 1.min(vis_q.len()))
            };
            let in_hand2 = held2.or_else(|| vis_q.get(rel_qc2).copied());
            let sc = sm.evaluate_board_with_bag(&b2, rem2, in_hand2, 0x7F);
            if sc < best_sc {
                best_sc = sc;
                best_b = b2;
                best_l = l2;
                best_rem = rem2;
                best_held = held2;
                best_qc = qc + rel_qc2;
            }
        }
        if best_rem == 0 {
            return step;
        }
        let target_g: usize = if best_l > 0 { 4 } else { 9 };
        let g = best_b.garbage_rows as usize;
        let unsp = (best_rem as usize).saturating_sub(g);
        let num = target_g.saturating_sub(g).min(unsp);
        if num > 0 {
            let old_r = best_b.rows as usize;
            if old_r + num >= 32 {
                return max_locks + 10;
            }
            for r in (0..old_r).rev() {
                best_b.data[r + num] = best_b.data[r];
            }
            for r in (0..num).rev() {
                let hole = holes[hc % holes.len()];
                hc += 1;
                best_b.data[r] = EMPTY_ROW | (0x3FF & !(1u16 << hole));
            }
            best_b.rows = (old_r + num) as u8;
            best_b.garbage_rows = (g + num) as u8;
        }
        board = best_b;
        held = best_held;
        rem_g = best_rem;
        qc = best_qc;
    }
    max_locks + 10
}

fn main() {
    let mut sm = SpatialValueModel::load_from_file(PINNED_MODEL_PATH).expect("load spatial_bc4.txt");
    sm.prepare_fast();
    let sm = Arc::new(sm);
    let fst = FastShapeTable::srs();
    let mut pgen = FastPlaceGen::new();
    let mut places = Vec::with_capacity(128);

    // ========================================================================
    // Part 1: Verify exact bit-for-bit aliasing in extract_spatial_features_ex
    // ========================================================================
    println!("=== WP4B (#6) Part 1: Exact Feature-Aliasing Proof for h5..h9 ===");
    let mut b_a = FastBoard::empty();
    b_a.rows = 9;
    b_a.garbage_rows = 9;
    let holes_a: [u16; 9] = [0, 2, 4, 6, 8, 1, 3, 5, 7]; // index 0 = bottom (h9), index 8 = top (h1)
    let holes_b: [u16; 9] = [9, 7, 5, 3, 1, 1, 3, 5, 7]; // IDENTICAL h1..h4 (indices 5..8), COMPLETELY DIFFERENT h5..h9 (indices 0..4)!
    for r in 0..9 {
        b_a.data[r] = EMPTY_ROW | (0x3FF & !(1u16 << holes_a[r]));
    }
    let mut b_b = b_a;
    for r in 0..9 {
        b_b.data[r] = EMPTY_ROW | (0x3FF & !(1u16 << holes_b[r]));
    }
    let mut act_a = [0u16; SPARSE_DIM];
    let mut den_a = [0.0f32; DENSE_DIM];
    let mut act_b = [0u16; SPARSE_DIM];
    let mut den_b = [0.0f32; DENSE_DIM];
    let na = extract_spatial_features_ex(&b_a, 50, Some(1), 0x7F, true, &mut act_a, &mut den_a);
    let nb = extract_spatial_features_ex(&b_b, 50, Some(1), 0x7F, true, &mut act_b, &mut den_b);
    assert_eq!(na, nb);
    assert_eq!(&act_a[..na], &act_b[..nb]);
    assert_eq!(den_a, den_b);
    let va = sm.evaluate_board_with_bag(&b_a, 50, Some(1), 0x7F);
    let vb = sm.evaluate_board_with_bag(&b_b, 50, Some(1), 0x7F);
    assert_eq!(va, vb);
    println!("  CONFIRMED: Changing ALL 5 deeper visible holes (h5..h9) yields BIT-FOR-BIT IDENTICAL sparse ({} bits), dense (90 floats), and V_bc4 ({})!", na, va);

    // ========================================================================
    // Part 2: Prevalence of g>=5 & h4..h9 Covering on External WR Bot Disagreements
    // ========================================================================
    let part3_only = std::env::args().any(|a| a == "--part3-only");
    if !part3_only {
        println!("\n=== WP4B (#6) Part 2: Deeper-Hole (h4..h9) Visibility & Covering on External WR Bot Replays ===");
    }
    let mut ai_s1 = FastAI::new(make_s1_config(sm.clone()));
    let mut total_m = 0usize;
    let mut g_ge_5 = 0usize;
    let mut g_ge_7 = 0usize;
    let mut disagree_g5 = 0usize;
    let mut wr_cov_h59_sum = 0usize;
    let mut bc4_cov_h59_sum = 0usize;
    let mut wr_cov_h49_sum = 0usize;
    let mut bc4_cov_h49_sum = 0usize;
    let mut o_disagree_g5 = 0usize;
    let mut o_wr_h59 = 0usize;
    let mut o_bc4_h59 = 0usize;

    let mut wr_cells_sum = 0usize;
    let mut bc4_cells_sum = 0usize;
    let mut wr_less_h59 = 0usize;
    let mut bc4_less_h59 = 0usize;

    for path in if part3_only { &[][..] } else { &["/tmp/out_1/placements.json", "/tmp/out_2/placements.json"][..] } {
        let pls: Vec<ExpertPlacement> =
            serde_json::from_reader(BufReader::new(File::open(path).unwrap())).unwrap();
        let mut bt = BagTracker::new();
        for pl in &pls {
            let obs = &pl.observable_at_turn_start;
            let root_board = ascii_to_fast_board(&obs.board_ascii, pl.garbage_height_before_lock);
            let target_board = ascii_to_fast_board(
                &pl.board_after_clear_before_garbage_ascii,
                pl.garbage_height_after_clear,
            );
            let hold_col = obs.hold_piece.as_deref().map(parse_color);
            let mut q_cols = Vec::with_capacity(6);
            q_cols.push(parse_color(&obs.active_piece));
            for p in &obs.visible_previews {
                q_cols.push(parse_color(p));
            }
            let bag_mask = bt.observe(hold_col, &q_cols);
            total_m += 1;
            if pl.garbage_height_before_lock >= 5 { g_ge_5 += 1; }
            if pl.garbage_height_before_lock >= 7 { g_ge_7 += 1; }

            if pl.garbage_height_before_lock >= 5 {
                let snap = Snapshot {
                    hold: hold_col,
                    queue: q_cols,
                    matrix: ascii_to_basic_matrix(&obs.board_ascii),
                };
                let ctx = GameContext {
                    garbage_rows: Some(pl.garbage_height_before_lock),
                    remaining_garbage: Some(pl.lines_remaining_before),
                    next_bag_mask: Some(bag_mask),
                };
                let res = ai_s1.search_with_ctx(&snap, ctx).unwrap();
                let fp = res.best_place;
                let mut bc4_b = root_board;
                let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                let (_, _, _) = bc4_b.place_and_sift(o, fp.norm_i, fp.norm_j);

                if !boards_equal(&bc4_b, &target_board) {
                    disagree_g5 += 1;
                    let wr_59 = blocks_over_holes_range(&target_board, 5, 9);
                    let bc_59 = blocks_over_holes_range(&bc4_b, 5, 9);
                    let wr_49 = blocks_over_holes_range(&target_board, 4, 9);
                    let bc_49 = blocks_over_holes_range(&bc4_b, 4, 9);
                    let stack_cells_of = |b: &FastBoard| -> usize {
                        ((b.garbage_rows as usize)..(b.rows as usize))
                            .map(|r| (b.data[r] & 0x3FF).count_ones() as usize)
                            .sum()
                    };
                    wr_cells_sum += stack_cells_of(&target_board);
                    bc4_cells_sum += stack_cells_of(&bc4_b);
                    if wr_59 < bc_59 { wr_less_h59 += 1; }
                    else if bc_59 < wr_59 { bc4_less_h59 += 1; }
                    wr_cov_h59_sum += wr_59;
                    bc4_cov_h59_sum += bc_59;
                    wr_cov_h49_sum += wr_49;
                    bc4_cov_h49_sum += bc_49;

                    let placed_char = if pl.hold_used {
                        hold_col.map(|c| c.as_char()).unwrap_or('?')
                    } else {
                        obs.active_piece.chars().next().unwrap_or('?')
                    };
                    if placed_char == 'O' {
                        o_disagree_g5 += 1;
                        o_wr_h59 += wr_59;
                        o_bc4_h59 += bc_59;
                    }
                }
            }
        }
    }
    println!(
        "  Visibility across {} moves: g>=5 in {}/{} ({:.1}%), g>=7 in {}/{} ({:.1}%)",
        total_m, g_ge_5, total_m, 100.0 * g_ge_5 as f64 / total_m as f64,
        g_ge_7, total_m, 100.0 * g_ge_7 as f64 / total_m as f64
    );
    if disagree_g5 > 0 {
        let n = disagree_g5 as f64;
        println!(
            "  On {} S1-disagreements with g>=5: mean blocks over h5..h9: WR_bot={:.2} vs BC4={:.2} (Δ={:+.2}, WR<BC4: {} vs {}) | over h4..h9: WR_bot={:.2} vs BC4={:.2} (Δ={:+.2})",
            disagree_g5,
            wr_cov_h59_sum as f64 / n, bc4_cov_h59_sum as f64 / n, (wr_cov_h59_sum as f64 - bc4_cov_h59_sum as f64) / n,
            wr_less_h59, bc4_less_h59,
            wr_cov_h49_sum as f64 / n, bc4_cov_h49_sum as f64 / n, (wr_cov_h49_sum as f64 - bc4_cov_h49_sum as f64) / n,
        );
        println!(
            "    Total stack_cells control: WR_bot={:.2} vs BC4={:.2} | h5..h9 share of stack: WR_bot={:.3} vs BC4={:.3}",
            wr_cells_sum as f64 / n, bc4_cells_sum as f64 / n,
            wr_cov_h59_sum as f64 / wr_cells_sum.max(1) as f64,
            bc4_cov_h59_sum as f64 / bc4_cells_sum.max(1) as f64,
        );
    }
    if o_disagree_g5 > 0 {
        let n = o_disagree_g5 as f64;
        println!(
            "  On {} O-piece disagreements with g>=5: mean blocks over h5..h9: WR_bot={:.2} vs BC4={:.2} (Δ={:+.2})",
            o_disagree_g5,
            o_wr_h59 as f64 / n, o_bc4_h59 as f64 / n, (o_wr_h59 as f64 - o_bc4_h59 as f64) / n,
        );
    }

    // ========================================================================
    // Part 3: Controlled Input-Aliasing Counterfactual Regret Test (g >= 7)
    // ========================================================================
    println!("\n=== WP4B (#6) Part 3: Controlled h5..h9 Aliasing Counterfactual Regret (Untouched Seeds 260001..=260030) ===");
    let mut helper_ai = FastAI::new(BeamConfig::default());
    let mut roll_pgen = FastPlaceGen::new();
    let mut roll_places = Vec::with_capacity(128);

    let mut pairs_tested = 0usize;
    let mut opt_diff_cnt = 0usize;
    let mut sum_alias_regret = 0.0f64;
    let mut sum_cv_regret = 0.0f64;
    let mut max_cv_regret = -1e9f64;
    let m_worlds = 32usize;
    let m_eval = 64usize;

    for seed in 260001u64..=260015 {
        let rules = Ruleset::guideline();
        let mut gcfg = BSConfig::default();
        gcfg.garbage.total_lines = Some(100);
        gcfg.prng_seed = Some(seed);
        let mut st = Stacker::new(rules.into(), gcfg);
        let mut bt = BagTracker::new();
        let mut ds_t = 0usize;
        let mut pcs_t = 0usize;

        while ds_t < 100 && pcs_t < 260 && st.current_piece_type().is_some() {
            pcs_t += 1;
            let snap = st.snapshot().unwrap();
            let g_rows = {
                let mut mg = 0u16;
                for ((r, _), cc) in st.matrix() {
                    if cc == 'G' { mg = mg.max(r + 1); }
                }
                mg
            };
            let rem_g = 100usize.saturating_sub(ds_t) as u16;
            let bag_mask = bt.observe(snap.hold, &snap.queue);
            let root_board = FastBoard::from_basic_matrix(&snap.matrix, g_rows);
            let hold0 = snap.hold.map(|c| color_to_idx(c) as u8);
            let vis_q: Vec<u8> = snap.queue.iter().map(|&c| color_to_idx(c) as u8).collect();
            let cur0 = vis_q.first().copied();
            let c_h0 = if hold0.is_some() { hold0 } else { vis_q.get(1).copied() };

            if g_rows >= 7 && pcs_t >= 20 {
                let eval_rem_g = g_rows;
                let mut board_b = root_board;
                let g = root_board.garbage_rows as usize;
                let h4_col = (!root_board.data[g - 4] & 0x3FF).trailing_zeros() as u16;
                let mut prev = h4_col;
                for hk in 5..=g {
                    let orig = (!root_board.data[g - hk] & 0x3FF).trailing_zeros() as u16;
                    let mut mir = 9u16.saturating_sub(orig);
                    if mir == prev {
                        mir = (mir + 1) % 10;
                    }
                    board_b.data[g - hk] = EMPTY_ROW | (0x3FF & !(1u16 << mir));
                    prev = mir;
                }

                pgen.generate_for_state(&fst, &root_board, cur0, c_h0, &mut places);
                let mut scored: Vec<(i64, FastPlace)> = Vec::new();
                for &fp in &places {
                    let mut b2 = root_board;
                    let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                    let (_, ds2, _) = b2.place_and_sift(o, fp.norm_i, fp.norm_j);
                    let (held2, qc2) = if hold0.is_some() {
                        if fp.did_hold { (cur0, 1.min(vis_q.len())) } else { (hold0, 1.min(vis_q.len())) }
                    } else if fp.did_hold { (cur0, 2.min(vis_q.len())) } else { (None, 1.min(vis_q.len())) };
                    let in_hand2 = held2.or_else(|| vis_q.get(qc2).copied());
                    let sc = sm.evaluate_board_with_bag(&b2, eval_rem_g.saturating_sub(ds2 as u16), in_hand2, 0x7F);
                    scored.push((sc, fp));
                }
                scored.sort_unstable_by_key(|x| x.0);
                let cands: Vec<FastPlace> = scored.into_iter().take(6).map(|x| x.1).collect();

                let gen_worlds = |seed_salt: u64, n_w: usize| -> Vec<(Vec<u8>, Vec<u16>)> {
                    let mut rng = seed.wrapping_mul(0xD6E8FEB86659FD93) ^ seed_salt;
                    let mut ws = Vec::with_capacity(n_w);
                    for _ in 0..n_w {
                        let mut bmask = bag_mask;
                        let mut fq = vis_q.clone();
                        for _ in 0..56 { fq.push(draw_from_bag(&mut bmask, &mut rng)); }
                        let mut ph = (splitmix64(&mut rng) % 10) as u16;
                        let mut hs = Vec::with_capacity(32);
                        for _ in 0..32 {
                            ph = (ph + ((splitmix64(&mut rng) % 9) as u16) + 1) % 10;
                            hs.push(ph);
                        }
                        ws.push((fq, hs));
                    }
                    ws
                };
                let worlds = gen_worlds(0xABCDEF, m_worlds);
                let eval_worlds = gen_worlds(0x9876543210, m_eval);

                let mut eval_on_board = |base_b: FastBoard, fp: FastPlace, ws: &[(Vec<u8>, Vec<u16>)]| -> f64 {
                    let mut sum = 0usize;
                    for (fq, hs) in ws {
                        let mut b2 = base_b;
                        let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                        let (_, ds2, _) = b2.place_and_sift(o, fp.norm_i, fp.norm_j);
                        let rem2 = eval_rem_g.saturating_sub(ds2 as u16);
                        let (held2, qc2) = if hold0.is_some() {
                            if fp.did_hold { (cur0, 1) } else { (hold0, 1) }
                        } else if fp.did_hold { (cur0, 2) } else { (None, 1) };
                        sum += 1 + rollout_legal_1ply(
                            &fst, &sm, &mut roll_pgen, &mut roll_places,
                            b2, held2, rem2, fq, qc2, hs, 0, 45,
                        );
                    }
                    sum as f64 / ws.len() as f64
                };

                let costs_a: Vec<f64> = cands.iter().map(|&fp| eval_on_board(root_board, fp, &worlds)).collect();
                let costs_b: Vec<f64> = cands.iter().map(|&fp| eval_on_board(board_b, fp, &worlds)).collect();

                let best_a = (0..cands.len()).min_by(|&i, &j| costs_a[i].partial_cmp(&costs_a[j]).unwrap()).unwrap();
                let best_b = (0..cands.len()).min_by(|&i, &j| costs_b[i].partial_cmp(&costs_b[j]).unwrap()).unwrap();
                let best_blind_idx = (0..cands.len())
                    .min_by(|&i, &j| (costs_a[i] + costs_b[i]).partial_cmp(&(costs_a[j] + costs_b[j])).unwrap())
                    .unwrap();
                let alias_regret = 0.5 * (costs_a[best_blind_idx] + costs_b[best_blind_idx])
                    - 0.5 * (costs_a[best_a] + costs_b[best_b]);

                // Cross-validate on FRESH independent eval_worlds (zero winner's-curse bias!)
                let cv_regret = if best_a == best_b {
                    0.0
                } else {
                    let ea_opt = eval_on_board(root_board, cands[best_a], &eval_worlds);
                    let eb_opt = eval_on_board(board_b, cands[best_b], &eval_worlds);
                    let ea_bl = eval_on_board(root_board, cands[best_blind_idx], &eval_worlds);
                    let eb_bl = eval_on_board(board_b, cands[best_blind_idx], &eval_worlds);
                    0.5 * (ea_bl + eb_bl) - 0.5 * (ea_opt + eb_opt)
                };

                pairs_tested += 1;
                if best_a != best_b { opt_diff_cnt += 1; }
                sum_alias_regret += alias_regret;
                sum_cv_regret += cv_regret;
                if cv_regret > max_cv_regret { max_cv_regret = cv_regret; }
                println!(
                    "  seed={} g={} | best_a={} best_b={} blind={} | in_sample_regret={:+.3} | FRESH_CV_regret={:+.3} pcs",
                    seed, g_rows, best_a, best_b, best_blind_idx, alias_regret, cv_regret
                );
                break;
            }

            // Fast 1-ply prefix advance
            pgen.generate_for_state(&fst, &root_board, cur0, c_h0, &mut places);
            if places.is_empty() { break; }
            let mut best_sc = i64::MAX;
            let mut best_fp = places[0];
            for &fp in &places {
                let mut b2 = root_board;
                let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                let (_, ds2, _) = b2.place_and_sift(o, fp.norm_i, fp.norm_j);
                let (held2, qc2) = if hold0.is_some() {
                    if fp.did_hold { (cur0, 1.min(vis_q.len())) } else { (hold0, 1.min(vis_q.len())) }
                } else if fp.did_hold { (cur0, 2.min(vis_q.len())) } else { (None, 1.min(vis_q.len())) };
                let in_hand2 = held2.or_else(|| vis_q.get(qc2).copied());
                let sc = sm.evaluate_board_with_bag(&b2, rem_g.saturating_sub(ds2 as u16), in_hand2, 0x7F);
                if sc < best_sc { best_sc = sc; best_fp = fp; }
            }
            if let Some(mut inps) = helper_ai.inputs_for_place(&snap.matrix, best_fp) {
                assert_eq!(inps.pop(), Some(Input::HD));
                st.run(inps);
                let (_l, ds) = st.hard_drop();
                ds_t += ds;
            } else { break; }
        }
    }

    if pairs_tested > 0 {
        println!(
            "  Tested {} paired (A, B) h5..h9-aliased states (g>=7, M_sel={}, M_eval={}):",
            pairs_tested, m_worlds, m_eval
        );
        println!(
            "    Optimal action flips between A and B: {}/{} ({:.1}%)",
            opt_diff_cnt, pairs_tested, 100.0 * opt_diff_cnt as f64 / pairs_tested as f64
        );
        println!(
            "    In-sample mean regret:  {:+.3} pcs/decision",
            sum_alias_regret / pairs_tested as f64
        );
        println!(
            "    FRESH-CV mean regret:   {:+.3} pcs/decision (max={:+.3})",
            sum_cv_regret / pairs_tested as f64, max_cv_regret
        );
    }
}
