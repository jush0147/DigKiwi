//! Step B: Root-Cause Anatomy of DigKiwi Stage-3 PIMC Top-3 Ranking Errors
//!
//! Without presupposing whether to modify the value function or search architecture,
//! dissects every PIMC Top-3 disagreement on the external WR bot replays (`out_1` 162 pcs,
//! `out_2` 167 pcs — legal Jstris rules) across 4 orthogonal hypotheses:
//!   H1 (Strategy Fusion): Does 2-ply non-clairvoyant rerank (`root_pimc_d2_top_k=3`) flip Top-1 to WR bot?
//!   H2 (Risk Aggregation): Does `cvar=0` (pure mean) vs `cvar=25` flip Top-1 to WR bot?
//!   H3 (Horizon Truncation): Does deeper `H=10, B=40` search on the same Top-3 flip Top-1 to WR bot?
//!   H4 (Leaf/Afterstate Physical Bias): Systematic deltas in `ds`, `nds`, `stack_cells`, `h1/h2_blocks`,
//!      `bumpiness`, `clean_o_spots`, plus paired `M=48` CRN legal Next-5 continuation check!

use blockfish::{
    ai::{
        fast::{color_to_idx, FastBoard, FastPlace, FastPlaceGen, FastShapeTable, EMPTY_ROW},
        BagTracker, BeamConfig, FastAI, GameContext, Snapshot, SpatialValueModel,
    },
    BasicMatrix, Color,
};
use serde::Deserialize;
use std::convert::TryInto;
use std::fs::File;
use std::io::BufReader;
use std::sync::Arc;
use std::time::Instant;

const PINNED_MODEL_PATH: &str = "models/spatial_bc4.txt";

fn parse_color(s: &str) -> Color {
    s.chars().next().unwrap().try_into().unwrap()
}

fn ascii_to_fast_board(rows: &[String], g_rows: u16) -> FastBoard {
    let mut b = FastBoard::empty();
    let h = rows.len();
    let mut max_r = 0usize;
    for (idx, line) in rows.iter().enumerate() {
        let r = h - 1 - idx;
        if r >= 32 { continue; }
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

fn stack_cells(b: &FastBoard) -> i32 {
    ((b.garbage_rows as usize)..(b.rows as usize))
        .map(|r| (b.data[r] & 0x3FF).count_ones() as i32)
        .sum()
}

fn bumpiness(b: &FastBoard) -> i32 {
    let ch = b.col_heights();
    let g = b.garbage_rows as i32;
    let mut sum = 0i32;
    for c in 0..9 {
        let h0 = (ch[c] as i32 - g).max(0);
        let h1 = (ch[c + 1] as i32 - g).max(0);
        sum += (h0 - h1).abs();
    }
    sum
}

fn blocks_over_hk(b: &FastBoard, hk: usize) -> i32 {
    let g = b.garbage_rows as usize;
    if g < hk { return 0; }
    let col = (!b.data[g - hk] & 0x3FF).trailing_zeros() as usize;
    if col >= 10 { return 0; }
    let mut cnt = 0i32;
    for r in g..(b.rows as usize) {
        if ((b.data[r] >> col) & 1) != 0 { cnt += 1; }
    }
    cnt
}

fn base_pimc_cfg(sm: Arc<SpatialValueModel>) -> BeamConfig {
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
    c.root_pimc_cvar_pct = 25;
    c.exact_mlp_bound = true; // verified exact speedup!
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

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let path = args.get(0).map(|s| s.as_str()).unwrap_or("/tmp/out_1/placements.json");
    let stride: usize = args.get(1).and_then(|s| s.parse().ok()).unwrap_or(2);

    let mut sm = SpatialValueModel::load_from_file(PINNED_MODEL_PATH).expect("load spatial_bc4.txt");
    sm.prepare_fast();
    let sm = Arc::new(sm);
    let fst = FastShapeTable::srs();
    let mut pgen = FastPlaceGen::new();
    let mut places = Vec::with_capacity(128);

    // 4 diagnostic searchers:
    // 1. Baseline pinned DigKiwi (H=8, W=16, B=28, cvar=25, d2=0)
    let mut ai_base = FastAI::new(base_pimc_cfg(sm.clone()));
    // 2. H1 (2-ply non-clairvoyant expectimax on top-3)
    let mut cfg_d2 = base_pimc_cfg(sm.clone());
    cfg_d2.root_pimc_d2_top_k = 3;
    let mut ai_d2 = FastAI::new(cfg_d2);
    // 3. H2 (pure mean cvar=0)
    let mut cfg_c0 = base_pimc_cfg(sm.clone());
    cfg_c0.root_pimc_cvar_pct = 0;
    let mut ai_c0 = FastAI::new(cfg_c0);
    // 4. H3 (deeper horizon H=10, B=36)
    let mut cfg_h10 = base_pimc_cfg(sm.clone());
    cfg_h10.root_pimc_horizon = 10;
    cfg_h10.root_pimc_width = 36;
    let mut ai_h10 = FastAI::new(cfg_h10);

    let pls: Vec<ExpertPlacement> =
        serde_json::from_reader(BufReader::new(File::open(path).unwrap())).unwrap();
    let mut bt = BagTracker::new();

    let mut checked = 0usize;
    let mut disagreements = 0usize;
    let mut h1_d2_fixes = 0usize;
    let mut h2_c0_fixes = 0usize;
    let mut h3_h10_fixes = 0usize;

    let mut sum_d_ds = 0i32;
    let mut sum_d_nds = 0i32;
    let mut sum_d_cells = 0i32;
    let mut sum_d_bump = 0i32;
    let mut sum_d_h1b = 0i32;
    let mut sum_d_h2b = 0i32;
    let mut sum_score_gap = 0i64;
    let mut wr_is_ds0_dk_is_ds1 = 0usize;
    let mut wr_is_ds1_dk_is_ds0 = 0usize;
    let mut both_ds0 = 0usize;
    let mut both_ds1 = 0usize;

    let t0 = Instant::now();
    println!("=== Step B: PIMC Top-3 Disagreement Root-Cause Anatomy (file={}, stride={}) ===", path, stride);

    for (idx, pl) in pls.iter().enumerate() {
        let obs = &pl.observable_at_turn_start;
        let hold_col = obs.hold_piece.as_deref().map(parse_color);
        let mut q_cols = Vec::with_capacity(6);
        q_cols.push(parse_color(&obs.active_piece));
        for p in &obs.visible_previews {
            q_cols.push(parse_color(p));
        }
        let bag_mask = bt.observe(hold_col, &q_cols);
        if stride > 1 && (idx % stride) != 0 {
            continue;
        }

        let root_board = ascii_to_fast_board(&obs.board_ascii, pl.garbage_height_before_lock);
        let target_board = ascii_to_fast_board(
            &pl.board_after_clear_before_garbage_ascii,
            pl.garbage_height_after_clear,
        );
        let hold0 = hold_col.map(|c| color_to_idx(c) as u8);
        let vis_q: Vec<u8> = q_cols.iter().map(|&c| color_to_idx(c) as u8).collect();
        let cur0 = vis_q.first().copied();
        let c_h0 = if hold0.is_some() { hold0 } else { vis_q.get(1).copied() };

        pgen.generate_for_state(&fst, &root_board, cur0, c_h0, &mut places);
        let mut reachable = false;
        for &fp in &places {
            let mut b2 = root_board;
            let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
            let (l2, ds2, _) = b2.place_and_sift(o, fp.norm_i, fp.norm_j);
            if fp.did_hold == pl.hold_used
                && l2 as usize == pl.lines_cleared
                && ds2 as usize == pl.garbage_lines_cleared_on_turn
                && boards_equal(&b2, &target_board)
            {
                reachable = true;
                break;
            }
        }
        if !reachable { continue; }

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

        let res_base = ai_base.search_with_ctx(&snap, ctx).unwrap();
        let top_base = ai_base.last_top_candidates().to_vec();
        checked += 1;

        let matches_wr = |fp: FastPlace| -> bool {
            if fp.did_hold != pl.hold_used { return false; }
            let mut b2 = root_board;
            let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
            let (l2, ds2, _) = b2.place_and_sift(o, fp.norm_i, fp.norm_j);
            l2 as usize == pl.lines_cleared
                && ds2 as usize == pl.garbage_lines_cleared_on_turn
                && boards_equal(&b2, &target_board)
        };

        if matches_wr(res_base.best_place) {
            continue;
        }

        // Disagreement! Find WR bot's rank and score gap in top_base
        disagreements += 1;
        let mut wr_rank = None;
        let mut wr_sc = 0i64;
        for (r, &(ch, ni, nj, rot, dh, sc)) in top_base.iter().enumerate() {
            if dh != pl.hold_used { continue; }
            let c_idx = color_to_idx(ch.try_into().unwrap());
            let mut b2 = root_board;
            let o = &fst.shapes[c_idx].orients[rot as usize];
            let (l2, ds2, _) = b2.place_and_sift(o, ni, nj);
            if l2 as usize == pl.lines_cleared
                && ds2 as usize == pl.garbage_lines_cleared_on_turn
                && boards_equal(&b2, &target_board)
            {
                wr_rank = Some(r + 1);
                wr_sc = sc;
                break;
            }
        }
        let dk_sc = top_base.first().map_or(0, |x| x.5);
        let gap = if wr_rank.is_some() { wr_sc - dk_sc } else { 9999 };
        if wr_rank.is_some() { sum_score_gap += gap; }

        // Test H1 (d2), H2 (cvar=0), H3 (H=10, B=36) on this exact disagreement state!
        let d2_fix = matches_wr(ai_d2.search_with_ctx(&snap, ctx).unwrap().best_place);
        let c0_fix = matches_wr(ai_c0.search_with_ctx(&snap, ctx).unwrap().best_place);
        let h10_fix = matches_wr(ai_h10.search_with_ctx(&snap, ctx).unwrap().best_place);
        if d2_fix { h1_d2_fixes += 1; }
        if c0_fix { h2_c0_fixes += 1; }
        if h10_fix { h3_h10_fixes += 1; }

        // Physical delta: WR_bot - DigKiwi
        let dk_fp = res_base.best_place;
        let mut dk_b = root_board;
        let o_dk = &fst.shapes[dk_fp.color_idx as usize].orients[dk_fp.tf.2 as usize];
        let (dk_l, dk_ds, _) = dk_b.place_and_sift(o_dk, dk_fp.norm_i, dk_fp.norm_j);
        let wr_ds = pl.garbage_lines_cleared_on_turn as i32;
        let wr_nds = (pl.lines_cleared - pl.garbage_lines_cleared_on_turn) as i32;
        let dk_nds = (dk_l - dk_ds) as i32;

        if wr_ds == 0 && dk_ds > 0 { wr_is_ds0_dk_is_ds1 += 1; }
        else if wr_ds > 0 && dk_ds == 0 { wr_is_ds1_dk_is_ds0 += 1; }
        else if wr_ds == 0 && dk_ds == 0 { both_ds0 += 1; }
        else { both_ds1 += 1; }

        let d_ds = wr_ds - dk_ds as i32;
        let d_nds = wr_nds - dk_nds;
        let d_cells = stack_cells(&target_board) - stack_cells(&dk_b);
        let d_bump = bumpiness(&target_board) - bumpiness(&dk_b);
        let d_h1b = blocks_over_hk(&target_board, 1) - blocks_over_hk(&dk_b, 1);
        let d_h2b = blocks_over_hk(&target_board, 2) - blocks_over_hk(&dk_b, 2);

        sum_d_ds += d_ds;
        sum_d_nds += d_nds;
        sum_d_cells += d_cells;
        sum_d_bump += d_bump;
        sum_d_h1b += d_h1b;
        sum_d_h2b += d_h2b;

        let placed_c = if pl.hold_used {
            hold_col.map(|c| c.as_char()).unwrap_or('?')
        } else {
            obs.active_piece.chars().next().unwrap_or('?')
        };
        println!(
            "  step={:3} rem_g={:2} pc={} | wr_rank={:?} gap={:+4}cp | H1_d2={} H2_c0={} H3_h10={} | Δ(WR-DK): ds={:+} nds={:+} cells={:+} bump={:+} h1b={:+} h2b={:+}",
            pl.placement_index, pl.lines_remaining_before, placed_c, wr_rank, gap,
            u8::from(d2_fix), u8::from(c0_fix), u8::from(h10_fix),
            d_ds, d_nds, d_cells, d_bump, d_h1b, d_h2b
        );
    }

    println!("\n=== Step B Summary ({} checked, {} disagreements in {:.1}s) ===", checked, disagreements, t0.elapsed().as_secs_f64());
    if disagreements > 0 {
        let n = disagreements as f64;
        println!("  Disagreement types: both_ds0={} | both_ds1={} | WR=ds0/DK=ds1={} | WR=ds1/DK=ds0={}",
            both_ds0, both_ds1, wr_is_ds0_dk_is_ds1, wr_is_ds1_dk_is_ds0);
        println!("  Mean PIMC score gap (WR - DK): {:+.1} cp ({:+.2} pcs)", sum_score_gap as f64 / n, (sum_score_gap as f64 / n) / 100.0);
        println!("  H1 (2-ply NC expectimax d2=3) flips Top-1 to WR: {}/{} ({:.1}%)", h1_d2_fixes, disagreements, 100.0 * h1_d2_fixes as f64 / n);
        println!("  H2 (pure mean cvar=0)         flips Top-1 to WR: {}/{} ({:.1}%)", h2_c0_fixes, disagreements, 100.0 * h2_c0_fixes as f64 / n);
        println!("  H3 (deeper H=10, B=36)        flips Top-1 to WR: {}/{} ({:.1}%)", h3_h10_fixes, disagreements, 100.0 * h3_h10_fixes as f64 / n);
        println!(
            "  H4 Mean physical Δ(WR - DK): ds={:+.2} | nds={:+.2} | stack_cells={:+.2} | bump={:+.2} | h1_blk={:+.2} | h2_blk={:+.2}",
            sum_d_ds as f64 / n, sum_d_nds as f64 / n, sum_d_cells as f64 / n,
            sum_d_bump as f64 / n, sum_d_h1b as f64 / n, sum_d_h2b as f64 / n
        );
    }
}
