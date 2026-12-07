//! WP3 (#3): Current-DigKiwi Pipeline Setup-Action Loss Diagnostic
//!
//! Instruments the EXACT current DigKiwi pipeline (frozen BC-4 `spatial_bc4.txt`,
//! `beam_width=80, max_per_root=16`, `margin=500, k_limit=14`, PIMC `w=16, h=8, b=28, cvar=25`):
//!
//! - Cohort A: Reconstructed expert 100L Cheese Race replays (`out_1` 162 pcs, `out_2` 167 pcs;
//!   328 Guideline-reachable decisions). Measures exact survival at:
//!     Stage 0 (FastPlaceGen) -> Stage 1 (beam_width=80 top-10) -> Stage 2 (margin=500) -> Stage 3 (PIMC Top-1 / Top-3)
//!   Stratified by: ds=0 setups vs ds=1 downstacks, O-piece placements, blocked h1 (blocks_over>0), and late-game (rem_g<=10).
//!
//! - Cohort B: Naturally occurring untouched BC-4 states (`seeds 250001..=250020`).
//!   Compares Stage-3 PIMC winner against:
//!     (i)  best Stage-1/2-DROPPED ds=0 setup candidate (proposal/filter loss)
//!     (ii) best Stage-2-SURVIVED candidate (final PIMC/evaluator ranking loss)
//!   using paired legal Next-5 continuation rollouts (M=48 CRN futures) to quantify where real regret occurs!

use block_stacker::{Config as BSConfig, Ruleset, Stacker};
use blockfish::{
    ai::{
        fast::{color_to_idx, FastBoard, FastPlace, FastPlaceGen, FastShapeTable, EMPTY_ROW},
        BagTracker, BeamConfig, FastAI, GameContext, Snapshot, SpatialValueModel,
    },
    BasicMatrix, Color, Input, StackerExt as _,
};
use serde::Deserialize;
use std::convert::TryInto;
use std::fs::File;
use std::io::BufReader;
use std::sync::Arc;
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

fn parse_color(s: &str) -> Color {
    let ch = s.chars().next().expect("non-empty color");
    ch.try_into().expect("valid piece char")
}

fn ascii_to_fast_board(rows: &[String], g_rows: u16) -> FastBoard {
    let mut b = FastBoard::empty();
    let h = rows.len();
    let mut max_r = 0usize;
    for (idx, line) in rows.iter().enumerate() {
        let r = h - 1 - idx; // bottom row is r=0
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

fn blocks_over_h1(b: &FastBoard) -> usize {
    if b.garbage_rows == 0 {
        return 0;
    }
    let g = b.garbage_rows as usize;
    let h1 = (!b.data[g - 1] & 0x3FF).trailing_zeros() as usize;
    if h1 >= 10 {
        return 0;
    }
    let mut cnt = 0usize;
    for r in g..(b.rows as usize) {
        if ((b.data[r] >> h1) & 1) != 0 {
            cnt += 1;
        }
    }
    cnt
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
    c.root_pimc_worlds = 0; // Stage 1 ONLY
    c
}

fn make_full_config(sm: Arc<SpatialValueModel>) -> BeamConfig {
    let mut c = make_s1_config(sm);
    c.root_pimc_prescreen_worlds = 0;
    c.root_pimc_roots = 32;
    c.root_pimc_fine_roots = 10;
    c.root_pimc_worlds = 16;
    c.root_pimc_horizon = 8;
    c.root_pimc_width = 28;
    c.root_pimc_margin = 500;
    c.root_pimc_weight_pct = 100;
    c.root_pimc_cvar_pct = 25;
    c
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
    placement_index: usize,
    observable_at_turn_start: ObsStart,
    hold_used: bool,
    lines_cleared: usize,
    garbage_lines_cleared_on_turn: usize,
    garbage_height_before_lock: u16,
    garbage_height_after_clear: u16,
    lines_remaining_before: u16,
    board_after_clear_before_garbage_ascii: Vec<String>,
}

#[derive(Default)]
struct StratStats {
    total: usize,
    s1_top10: usize,
    s2_margin_pass: usize,
    s3_pimc_top3: usize,
    s3_pimc_top1: usize,
}

impl StratStats {
    fn record(&mut self, in_s1: bool, in_s2: bool, in_s3_top3: bool, in_s3_top1: bool) {
        self.total += 1;
        if in_s1 { self.s1_top10 += 1; }
        if in_s2 { self.s2_margin_pass += 1; }
        if in_s3_top3 { self.s3_pimc_top3 += 1; }
        if in_s3_top1 { self.s3_pimc_top1 += 1; }
    }

    fn print(&self, label: &str) {
        if self.total == 0 {
            return;
        }
        let n = self.total as f64;
        println!(
            "  {:22} | n={:3} | S1_top10={:5.1}% ({:3}) | S2_margin500={:5.1}% ({:3}) | S3_PIMC_top3={:5.1}% ({:3}) | S3_PIMC_top1={:5.1}% ({:3})",
            label,
            self.total,
            100.0 * self.s1_top10 as f64 / n, self.s1_top10,
            100.0 * self.s2_margin_pass as f64 / n, self.s2_margin_pass,
            100.0 * self.s3_pimc_top3 as f64 / n, self.s3_pimc_top3,
            100.0 * self.s3_pimc_top1 as f64 / n, self.s3_pimc_top1,
        );
    }
}

fn run_cohort_a_experts(sm: Arc<SpatialValueModel>, paths: &[&str], run_pimc: bool, stride: usize) {
    println!(
        "=== WP3 (#3) Cohort A: Exact Current-DigKiwi Pipeline Loss on External WR Bot Games (run_pimc={}, stride={}) ===",
        run_pimc, stride
    );
    let fst = FastShapeTable::srs();
    let mut pgen = FastPlaceGen::new();
    let mut places = Vec::with_capacity(128);
    let mut ai_s1 = FastAI::new(make_s1_config(sm.clone()));
    let mut ai_full = FastAI::new(make_full_config(sm));

    let mut all = StratStats::default();
    let mut ds0 = StratStats::default();
    let mut ds1 = StratStats::default();
    let mut o_piece = StratStats::default();
    let mut blocked_h1 = StratStats::default();
    let mut open_h1_ds0 = StratStats::default();
    let mut late_game = StratStats::default();

    let mut unreachable = 0usize;
    let mut s1_drop_examples: Vec<String> = Vec::new();
    let mut s2_margin_drop_examples: Vec<String> = Vec::new();
    let t0 = Instant::now();

    for path in paths {
        let pls: Vec<ExpertPlacement> =
            serde_json::from_reader(BufReader::new(File::open(path).expect("open expert placements")))
                .expect("parse placements");
        let mut bt = BagTracker::new();
        let tag = path.split('/').rev().nth(1).unwrap_or("?");

        for (step_idx, pl) in pls.iter().enumerate() {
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
            if stride > 1 && (step_idx % stride) != 0 {
                continue;
            }
            let hold0 = hold_col.map(|c| color_to_idx(c) as u8);
            let vis_q: Vec<u8> = q_cols.iter().map(|&c| color_to_idx(c) as u8).collect();
            let cur0 = vis_q.first().copied();
            let c_h0 = if hold0.is_some() { hold0 } else { vis_q.get(1).copied() };

            pgen.generate_for_state(&fst, &root_board, cur0, c_h0, &mut places);
            let mut match_fp: Option<FastPlace> = None;
            for &fp in &places {
                let mut b2 = root_board;
                let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                let (l2, ds2, _) = b2.place_and_sift(o, fp.norm_i, fp.norm_j);
                if fp.did_hold == pl.hold_used
                    && l2 as usize == pl.lines_cleared
                    && ds2 as usize == pl.garbage_lines_cleared_on_turn
                    && boards_equal(&b2, &target_board)
                {
                    match_fp = Some(fp);
                    break;
                }
            }
            let Some(exp_fp) = match_fp else {
                unreachable += 1;
                continue;
            };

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

            // Stage 1: beam_width=80, max_per_root=16, no PIMC
            let _ = ai_s1.search_with_ctx(&snap, ctx);
            let s1_top = ai_s1.last_top_candidates();
            let best_s1 = s1_top.first().map_or(0, |x| x.5);

            // Check if expert move is in S1 top-10 (match by resulting afterstate + did_hold)
            let find_in_top = |top: &[(char, i16, i16, u8, bool, i64)]| -> Option<(usize, i64)> {
                for (rank, &(ch, ni, nj, rot, dh, sc)) in top.iter().enumerate() {
                    if dh != pl.hold_used {
                        continue;
                    }
                    let c_idx = color_to_idx(ch.try_into().unwrap());
                    let mut b2 = root_board;
                    let o = &fst.shapes[c_idx].orients[rot as usize];
                    let (l2, ds2, _) = b2.place_and_sift(o, ni, nj);
                    if l2 as usize == pl.lines_cleared
                        && ds2 as usize == pl.garbage_lines_cleared_on_turn
                        && boards_equal(&b2, &target_board)
                    {
                        return Some((rank, sc));
                    }
                }
                None
            };

            let s1_hit = find_in_top(s1_top);
            let in_s1 = s1_hit.is_some();
            let in_s2 = match s1_hit {
                Some((_, sc)) => (sc - best_s1) <= 500,
                None => false,
            };

            // Stage 3: Full pinned DigKiwi PIMC
            let (in_s3_top3, in_s3_top1) = if run_pimc && in_s1 {
                let _ = ai_full.search_with_ctx(&snap, ctx);
                let s3_top = ai_full.last_top_candidates();
                match find_in_top(s3_top) {
                    Some((r, _)) => (r < 3, r == 0),
                    None => (false, false),
                }
            } else {
                (false, false)
            };

            let is_ds0 = pl.garbage_lines_cleared_on_turn == 0;
            let placed_char = if pl.hold_used {
                hold_col
                    .map(|c| c.as_char())
                    .or_else(|| obs.visible_previews.first().and_then(|s| s.chars().next()))
                    .unwrap_or('?')
            } else {
                obs.active_piece.chars().next().unwrap_or('?')
            };
            let bo = blocks_over_h1(&root_board);

            all.record(in_s1, in_s2, in_s3_top3, in_s3_top1);
            if is_ds0 { ds0.record(in_s1, in_s2, in_s3_top3, in_s3_top1); }
            else { ds1.record(in_s1, in_s2, in_s3_top3, in_s3_top1); }
            if placed_char == 'O' { o_piece.record(in_s1, in_s2, in_s3_top3, in_s3_top1); }
            if bo > 0 { blocked_h1.record(in_s1, in_s2, in_s3_top3, in_s3_top1); }
            if bo == 0 && is_ds0 { open_h1_ds0.record(in_s1, in_s2, in_s3_top3, in_s3_top1); }
            if pl.lines_remaining_before <= 10 { late_game.record(in_s1, in_s2, in_s3_top3, in_s3_top1); }

            let _ = exp_fp;
            if !in_s1 && s1_drop_examples.len() < 8 {
                s1_drop_examples.push(format!(
                    "{} step={:3} rem_g={:2} piece={} hold={} ds={} l={} bo={}",
                    tag, pl.placement_index, pl.lines_remaining_before, placed_char, pl.hold_used,
                    pl.garbage_lines_cleared_on_turn, pl.lines_cleared, bo
                ));
            } else if in_s1 && !in_s2 && s2_margin_drop_examples.len() < 8 {
                let (_, sc) = s1_hit.unwrap();
                s2_margin_drop_examples.push(format!(
                    "{} step={:3} rem_g={:2} piece={} hold={} ds={} l={} bo={} s1_gap=+{}",
                    tag, pl.placement_index, pl.lines_remaining_before, placed_char, pl.hold_used,
                    pl.garbage_lines_cleared_on_turn, pl.lines_cleared, bo, sc - best_s1
                ));
            }
        }
    }

    println!(
        "  Processed {} reachable expert moves ({} unreachable = Jstris 180-spin) in {:.1}s:",
        all.total,
        unreachable,
        t0.elapsed().as_secs_f64()
    );
    all.print("ALL MOVES");
    ds1.print("DS > 0 (downstack)");
    ds0.print("DS == 0 (setup)");
    open_h1_ds0.print("Open-h1 DS==0 setup");
    o_piece.print("O-piece placement");
    blocked_h1.print("Blocked h1 (bo > 0)");
    late_game.print("Late-game (rem_g<=10)");

    println!("\n  Sample Stage-1 Dropped Expert Moves (outside S1 top-10):");
    for s in &s1_drop_examples {
        println!("    - {}", s);
    }
    println!("  Sample Stage-2 Margin>500 Dropped Expert Moves:");
    for s in &s2_margin_drop_examples {
        println!("    - {}", s);
    }
}

/// Fast legal Next-5 1-ply BC-4 continuation rollout (strictly p=5) to evaluate whether
/// Stage-1-dropped vs Stage-2-survived candidates actually outperform the PIMC winner!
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

fn run_cohort_b_natural_bc4(sm: Arc<SpatialValueModel>) {
    println!("\n=== WP3 (#3) Cohort B: Natural BC-4 States — Stage-1 Dropped vs Stage-2 Survived Continuation Value (seeds 250001..=250020) ===");
    let fst = FastShapeTable::srs();
    let mut ai_s1 = FastAI::new(make_s1_config(sm.clone()));
    let mut ai_full = FastAI::new(make_full_config(sm.clone()));
    let mut helper_ai = FastAI::new(BeamConfig::default());
    let mut pgen = FastPlaceGen::new();
    let mut places = Vec::with_capacity(128);
    let mut roll_pgen = FastPlaceGen::new();
    let mut roll_places = Vec::with_capacity(128);

    let mut states_eval = 0usize;
    let mut dropped_beats_winner = 0usize;
    let mut survived_beats_winner = 0usize;
    let mut sum_winner_cost = 0.0f64;
    let mut sum_best_survived_cost = 0.0f64;
    let mut sum_best_dropped_cost = 0.0f64;
    let m_worlds = 32usize;

    for seed in 250001u64..=250030 {
        let rules = Ruleset::guideline();
        let mut gcfg = BSConfig::default();
        gcfg.garbage.total_lines = Some(100);
        gcfg.prng_seed = Some(seed);
        let mut st = Stacker::new(rules.into(), gcfg);
        let mut bt = BagTracker::new();
        let mut ds_t = 0usize;
        let mut pcs_t = 0usize;

        while ds_t < 100 && pcs_t < 350 && st.current_piece_type().is_some() {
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

            // Sample one natural state per game at rem_g == 10
            if rem_g == 10 {
                let ctx = GameContext {
                    garbage_rows: Some(g_rows),
                    remaining_garbage: Some(rem_g),
                    next_bag_mask: Some(bag_mask),
                };
                let _ = ai_s1.search_with_ctx(&snap, ctx);
                let s1_top: Vec<_> = ai_s1.last_top_candidates().to_vec();
                let res_full = ai_full.search_with_ctx(&snap, ctx).unwrap();
                let winner_fp = res_full.best_place;

                pgen.generate_for_state(&fst, &root_board, cur0, c_h0, &mut places);
                let best_s1 = s1_top.first().map_or(0, |x| x.5);
                let is_in_s1 = |fp: FastPlace| -> Option<i64> {
                    for &(_, ni, nj, rot, dh, sc) in &s1_top {
                        if ni == fp.norm_i && nj == fp.norm_j && rot == fp.tf.2 as u8 && dh == fp.did_hold {
                            return Some(sc);
                        }
                    }
                    None
                };

                let mut survived_cands: Vec<FastPlace> = Vec::new();
                let mut dropped_scored: Vec<(i64, FastPlace)> = Vec::new();
                for &fp in &places {
                    if fp.norm_i == winner_fp.norm_i && fp.norm_j == winner_fp.norm_j
                        && fp.tf.2 == winner_fp.tf.2 && fp.did_hold == winner_fp.did_hold
                    {
                        continue;
                    }
                    if let Some(sc) = is_in_s1(fp) {
                        if sc - best_s1 <= 500 && survived_cands.len() < 4 {
                            survived_cands.push(fp);
                        }
                    } else {
                        let mut b2 = root_board;
                        let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                        let (_, ds2, _) = b2.place_and_sift(o, fp.norm_i, fp.norm_j);
                        let sc1 = sm.evaluate_board_with_bag(&b2, rem_g.saturating_sub(ds2 as u16), None, 0x7F);
                        dropped_scored.push((sc1, fp));
                    }
                }
                dropped_scored.sort_unstable_by_key(|x| x.0);
                let dropped_cands: Vec<FastPlace> = dropped_scored.into_iter().take(4).map(|x| x.1).collect();

                let init_prev = if root_board.garbage_rows > 0 {
                    let h0 = (!root_board.data[0] & 0x3FF).trailing_zeros() as u16;
                    if h0 < 10 { Some(h0) } else { None }
                } else { None };
                let mut rng = seed.wrapping_mul(0x9E3779B97F4A7C15) ^ 0xCAFEBABE;
                let mut worlds = Vec::with_capacity(m_worlds);
                for _ in 0..m_worlds {
                    let mut bmask = bag_mask;
                    let mut fq = vis_q.clone();
                    for _ in 0..56 { fq.push(draw_from_bag(&mut bmask, &mut rng)); }
                    let mut ph = init_prev.unwrap_or_else(|| (splitmix64(&mut rng) % 10) as u16);
                    let mut hs = Vec::with_capacity(48);
                    for _ in 0..48 {
                        ph = (ph + ((splitmix64(&mut rng) % 9) as u16) + 1) % 10;
                        hs.push(ph);
                    }
                    worlds.push((fq, hs));
                }

                let mut eval_fp = |fp: FastPlace| -> f64 {
                    let mut sum = 0usize;
                    for (fq, hs) in &worlds {
                        let mut b2 = root_board;
                        let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                        let (l2, ds2, _) = b2.place_and_sift(o, fp.norm_i, fp.norm_j);
                        let rem2 = rem_g.saturating_sub(ds2 as u16);
                        let (held2, qc2) = if hold0.is_some() {
                            if fp.did_hold { (cur0, 1) } else { (hold0, 1) }
                        } else if fp.did_hold { (cur0, 2) } else { (None, 1) };
                        let target_g: usize = if l2 > 0 { 4 } else { 9 };
                        let g = b2.garbage_rows as usize;
                        let unsp = (rem2 as usize).saturating_sub(g);
                        let num = target_g.saturating_sub(g).min(unsp);
                        let mut hc1 = 0usize;
                        if num > 0 && (b2.rows as usize) + num < 32 {
                            let old_r = b2.rows as usize;
                            for r in (0..old_r).rev() { b2.data[r + num] = b2.data[r]; }
                            for r in (0..num).rev() {
                                b2.data[r] = EMPTY_ROW | (0x3FF & !(1u16 << hs[hc1]));
                                hc1 += 1;
                            }
                            b2.rows = (old_r + num) as u8;
                            b2.garbage_rows = (g + num) as u8;
                        }
                        sum += 1 + rollout_legal_1ply(
                            &fst, &sm, &mut roll_pgen, &mut roll_places,
                            b2, held2, rem2, fq, qc2, hs, hc1, 45,
                        );
                    }
                    sum as f64 / m_worlds as f64
                };

                let w_cost = eval_fp(winner_fp);
                let best_surv = survived_cands.iter().map(|&fp| eval_fp(fp)).fold(w_cost, f64::min);
                let best_drop = dropped_cands.iter().map(|&fp| eval_fp(fp)).fold(w_cost, f64::min);
                states_eval += 1;
                sum_winner_cost += w_cost;
                sum_best_survived_cost += best_surv;
                sum_best_dropped_cost += best_drop;
                if best_surv < w_cost - 0.5 { survived_beats_winner += 1; }
                if best_drop < w_cost - 0.5 { dropped_beats_winner += 1; }
                println!(
                    "  seed={} rem_g=10 | winner={:.2} | best_survived={:.2} (Δ={:+.2}) | best_dropped={:.2} (Δ={:+.2})",
                    seed, w_cost, best_surv, best_surv - w_cost, best_drop, best_drop - w_cost
                );
                break;
            }

            // Fast 1-ply prefix advance (with legal in_hand2)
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
                } else if fp.did_hold {
                    (cur0, 2.min(vis_q.len()))
                } else {
                    (None, 1.min(vis_q.len()))
                };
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

    if states_eval > 0 {
        let n = states_eval as f64;
        println!("  Evaluated {} natural BC-4 states at rem_g=10 (M={} CRN legal futures):", states_eval, m_worlds);
        println!("    PIMC Winner mean continuation cost:            {:.2} pcs", sum_winner_cost / n);
        println!("    Best Stage-2-SURVIVED alt (PIMC ranking loss): {:.2} pcs (beats winner by >0.5pc in {}/{} states)", sum_best_survived_cost / n, survived_beats_winner, states_eval);
        println!("    Best Stage-1-DROPPED  alt (proposal loss):     {:.2} pcs (beats winner by >0.5pc in {}/{} states)", sum_best_dropped_cost / n, dropped_beats_winner, states_eval);
    }
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let mode = args.first().map(|s| s.as_str()).unwrap_or("cohort-a-s12");
    let mut sm = SpatialValueModel::load_from_file(PINNED_MODEL_PATH).expect("load spatial_bc4.txt");
    sm.prepare_fast();
    let sm = Arc::new(sm);

    match mode {
        "cohort-a-s12" => {
            run_cohort_a_experts(
                sm,
                &["/tmp/out_1/placements.json", "/tmp/out_2/placements.json"],
                false,
                1,
            );
        }
        "cohort-a-pimc" => {
            let f = args.get(1).map(|s| s.as_str()).unwrap_or("/tmp/out_1/placements.json");
            let stride: usize = args.get(2).and_then(|s| s.parse().ok()).unwrap_or(3);
            run_cohort_a_experts(sm, &[f], true, stride);
        }
        "cohort-b" => {
            run_cohort_b_natural_bc4(sm);
        }
        other => panic!("unknown mode: {}", other),
    }
}
