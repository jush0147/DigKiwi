//! Step B Deep Diagnosis: True Legal Next-5 Continuation Evaluation & Tie-Break / Bias Anatomy
//!
//! For every Stage-3 PIMC disagreement (DK vs external WR bot) on `out_1` and `out_2`,
//! measures:
//!   1. `pimc_gap` (WR - DK in cp), `s1_gap` (Stage-1 deterministic beam), `v1_gap` (1-ply BC-4 value)
//!   2. `M=64` CRN legal Next-5 full-to-finish (`rem_g=0`) 1-ply BC-4 continuation delta `ΔL_1ply(WR - DK)`
//!   3. `M=32` CRN legal Next-5 10-ply `beam_width=16` continuation delta `ΔL_b16(WR - DK)`
//!   4. Split summary for Exact/Near Ties (`gap <= 2cp`) vs Non-Tie Disagreements (`gap > 2cp`).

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

fn idx_to_color(idx: u8) -> Color {
    // color_to_idx order in fast.rs: I=0, O=1, T=2, S=3, Z=4, J=5, L=6
    const CHARS: [char; 7] = ['I', 'O', 'T', 'S', 'Z', 'J', 'L'];
    CHARS[idx as usize].try_into().unwrap()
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

fn fast_board_to_basic_matrix(b: &FastBoard) -> BasicMatrix {
    let mut mat = BasicMatrix::with_cols(10);
    for r in 0..(b.rows as usize) {
        let bits = b.data[r] & 0x3FF;
        for c in 0..10 {
            if ((bits >> c) & 1) != 0 {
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

/// Simple deterministic xorshift64* PRNG for CRN worlds
struct Rng(u64);
impl Rng {
    fn next_u64(&mut self) -> u64 {
        let mut x = self.0;
        x ^= x >> 12;
        x ^= x << 25;
        x ^= x >> 27;
        self.0 = x;
        x.wrapping_mul(0x2545F4914F6CDD1D)
    }
    fn next_usize(&mut self, n: usize) -> usize {
        (self.next_u64() as usize) % n
    }
}

/// Generate a 7-bag future piece stream starting from `bag_mask`
fn gen_bag_stream(rng: &mut Rng, init_mask: u8, len: usize) -> Vec<u8> {
    let mut out = Vec::with_capacity(len);
    let mut mask = init_mask & 0x7F;
    if mask == 0 { mask = 0x7F; }
    while out.len() < len {
        let mut bag = Vec::with_capacity(7);
        for c in 0..7u8 {
            if (mask & (1 << c)) != 0 {
                bag.push(c);
            }
        }
        // Fisher-Yates shuffle
        for i in (1..bag.len()).rev() {
            let j = rng.next_usize(i + 1);
            bag.swap(i, j);
        }
        for c in bag {
            out.push(c);
            if out.len() >= len { break; }
        }
        mask = 0x7F;
    }
    out
}

/// Generate garbage hole columns (no adjacent identical holes)
fn gen_hole_stream(rng: &mut Rng, prev_hole: usize, len: usize) -> Vec<usize> {
    let mut out = Vec::with_capacity(len);
    let mut last = prev_hole;
    for _ in 0..len {
        let mut h = rng.next_usize(9);
        if h >= last { h += 1; }
        out.push(h);
        last = h;
    }
    out
}

/// Push one garbage row with hole at `hole_col` onto bottom of FastBoard
fn push_bottom_garbage(b: &mut FastBoard, hole_col: usize) {
    let n = (b.rows as usize).min(31);
    for r in (0..n).rev() {
        b.data[r + 1] = b.data[r];
    }
    b.data[0] = EMPTY_ROW | (0x3FFu16 & !(1u16 << hole_col));
    b.rows = (n + 1).min(32) as u8;
    b.garbage_rows = (b.garbage_rows + 1).min(32);
}

/// Apply Jstris 100L Cheese Race refill (maintain up to 9 garbage rows while unspawned > 0)
fn refill_cheese(b: &mut FastBoard, rem_g: u16, holes: &[usize], hole_ptr: &mut usize) {
    let target_g = rem_g.min(9) as u8;
    while b.garbage_rows < target_g && *hole_ptr < holes.len() {
        push_bottom_garbage(b, holes[*hole_ptr]);
        *hole_ptr += 1;
    }
}

/// Apply a single FastPlace and advance (board, hold, queue_pos, rem_g, hole_ptr)
fn apply_move(
    fst: &FastShapeTable,
    b: &mut FastBoard,
    hold: &mut Option<u8>,
    q: &[u8],
    q_pos: &mut usize,
    rem_g: &mut u16,
    holes: &[usize],
    hole_ptr: &mut usize,
    fp: FastPlace,
) {
    let cur = q[*q_pos];
    if fp.did_hold {
        if hold.is_some() {
            *hold = Some(cur);
            *q_pos += 1;
        } else {
            *hold = Some(cur);
            *q_pos += 2;
        }
    } else {
        *q_pos += 1;
    }
    let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
    let (_, ds, _) = b.place_and_sift(o, fp.norm_i, fp.norm_j);
    *rem_g = rem_g.saturating_sub(ds as u16);
    refill_cheese(b, *rem_g, holes, hole_ptr);
}

/// Legal Next-5 12-ply beam_width=16 rollout returning (est_at_6ply, est_at_12ply)
fn rollout_beam16_12ply(
    fst: &FastShapeTable,
    sm: &SpatialValueModel,
    ai_b16: &mut FastAI,
    mut b: FastBoard,
    mut hold: Option<u8>,
    q: &[u8],
    mut q_pos: usize,
    mut rem_g: u16,
    holes: &[usize],
    mut hole_ptr: usize,
) -> (f64, f64) {
    let mut pcs = 1usize;
    let mut est6 = 0.0f64;
    let mut bt = BagTracker::new();
    for step in 1..=12usize {
        if rem_g > 0 && q_pos + 6 < q.len() {
            let hold_col = hold.map(idx_to_color);
            let q_cols: Vec<Color> = q[q_pos..(q_pos + 6)].iter().map(|&c| idx_to_color(c)).collect();
            let bag_mask = bt.observe(hold_col, &q_cols);
            let snap = Snapshot {
                hold: hold_col,
                queue: q_cols,
                matrix: fast_board_to_basic_matrix(&b),
            };
            let ctx = GameContext {
                garbage_rows: Some(b.garbage_rows as u16),
                remaining_garbage: Some(rem_g),
                next_bag_mask: Some(bag_mask),
            };
            let res = match ai_b16.search_with_ctx(&snap, ctx) {
                Some(r) => r,
                None => return (320.0, 320.0),
            };
            apply_move(fst, &mut b, &mut hold, q, &mut q_pos, &mut rem_g, holes, &mut hole_ptr, res.best_place);
            pcs += 1;
        }
        if step == 6 {
            est6 = if rem_g == 0 {
                pcs as f64
            } else {
                pcs as f64 + (sm.evaluate_board_with_bag(&b, rem_g, hold, 0x7F) as f64) / 100.0
            };
        }
    }
    let est12 = if rem_g == 0 {
        pcs as f64
    } else {
        pcs as f64 + (sm.evaluate_board_with_bag(&b, rem_g, hold, 0x7F) as f64) / 100.0
    };
    (est6, est12)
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
    c.exact_mlp_bound = true;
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
    let paths: Vec<&str> = if args.is_empty() {
        vec!["/tmp/out_1/placements.json", "/tmp/out_2/placements.json"]
    } else {
        args.iter().map(|s| s.as_str()).collect()
    };

    let mut sm = SpatialValueModel::load_from_file(PINNED_MODEL_PATH).expect("load spatial_bc4.txt");
    sm.prepare_fast();
    let sm = Arc::new(sm);
    let fst = FastShapeTable::srs();
    let mut pgen = FastPlaceGen::new();
    let mut places = Vec::with_capacity(128);

    let mut ai_pimc = FastAI::new(base_pimc_cfg(sm.clone()));
    let mut cfg_s1 = base_pimc_cfg(sm.clone());
    cfg_s1.root_pimc_worlds = 0;
    let mut ai_s1 = FastAI::new(cfg_s1);

    let mut cfg_b16 = base_pimc_cfg(sm.clone());
    cfg_b16.root_pimc_worlds = 0;
    cfg_b16.beam_width = 16;
    cfg_b16.max_per_root = 6;
    cfg_b16.bag_det_extend = false;
    let mut ai_b16 = FastAI::new(cfg_b16);

    let m_1ply = 32usize;
    let m_b16 = 16usize;
    let stride = 3usize;

    let mut tie_n = 0usize;
    let mut tie_sum_1ply = 0.0f64;
    let mut tie_sum_b16 = 0.0f64;
    let mut tie_wr_wins_b16 = 0usize;
    let mut tie_s1_agrees_wr = 0usize;
    let mut tie_v1_agrees_wr = 0usize;
    let mut tie_cells_agrees_wr = 0usize;
    let mut tie_ds_agrees_wr = 0usize;

    let mut nontie_n = 0usize;
    let mut nontie_sum_1ply = 0.0f64;
    let mut nontie_sum_b16 = 0.0f64;
    let mut nontie_wr_wins_b16 = 0usize;
    let mut nontie_s1_agrees_wr = 0usize;
    let mut nontie_v1_agrees_wr = 0usize;

    let t0 = Instant::now();
    println!("=== Step B Deep Diagnosis: True Legal Next-5 Continuations (M_1ply={}, M_b16={}, stride={}) ===", m_1ply, m_b16, stride);

    for path in &paths {
        println!("\n--- File: {} ---", path);
        let target_steps: Vec<usize> = if path.contains("out_1") {
            vec![7, 13, 19, 25, 49, 61, 82, 100]
        } else if path.contains("out_2") {
            vec![22, 28, 112, 121, 139]
        } else {
            vec![]
        };
        let pls: Vec<ExpertPlacement> =
            serde_json::from_reader(BufReader::new(File::open(path).unwrap())).unwrap();
        let mut bt = BagTracker::new();

        for (idx, pl) in pls.iter().enumerate() {
            let obs = &pl.observable_at_turn_start;
            let hold_col = obs.hold_piece.as_deref().map(parse_color);
            let mut q_cols = Vec::with_capacity(6);
            q_cols.push(parse_color(&obs.active_piece));
            for p in &obs.visible_previews {
                q_cols.push(parse_color(p));
            }
            let bag_mask = bt.observe(hold_col, &q_cols);
            if !target_steps.is_empty() {
                if !target_steps.contains(&pl.placement_index) { continue; }
            } else if (idx % stride) != 0 {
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
            let mut wr_fp_opt: Option<FastPlace> = None;
            for &fp in &places {
                let mut b2 = root_board;
                let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                let (l2, ds2, _) = b2.place_and_sift(o, fp.norm_i, fp.norm_j);
                if fp.did_hold == pl.hold_used
                    && l2 as usize == pl.lines_cleared
                    && ds2 as usize == pl.garbage_lines_cleared_on_turn
                    && boards_equal(&b2, &target_board)
                {
                    wr_fp_opt = Some(fp);
                    break;
                }
            }
            let wr_fp = match wr_fp_opt {
                Some(fp) => fp,
                None => continue,
            };

            let snap = Snapshot {
                hold: hold_col,
                queue: q_cols.clone(),
                matrix: fast_board_to_basic_matrix(&root_board),
            };
            let ctx = GameContext {
                garbage_rows: Some(pl.garbage_height_before_lock),
                remaining_garbage: Some(pl.lines_remaining_before),
                next_bag_mask: Some(bag_mask),
            };

            let res_pimc = ai_pimc.search_with_ctx(&snap, ctx).unwrap();
            let dk_fp = res_pimc.best_place;
            if dk_fp.did_hold == wr_fp.did_hold
                && dk_fp.color_idx == wr_fp.color_idx
                && dk_fp.norm_i == wr_fp.norm_i
                && dk_fp.norm_j == wr_fp.norm_j
                && dk_fp.tf.2 == wr_fp.tf.2
            {
                continue;
            }
            // Check exact board equivalence too
            let mut dk_b = root_board;
            let o_dk = &fst.shapes[dk_fp.color_idx as usize].orients[dk_fp.tf.2 as usize];
            let (dk_l, dk_ds, _) = dk_b.place_and_sift(o_dk, dk_fp.norm_i, dk_fp.norm_j);
            if dk_fp.did_hold == wr_fp.did_hold
                && dk_l as usize == pl.lines_cleared
                && dk_ds as usize == pl.garbage_lines_cleared_on_turn
                && boards_equal(&dk_b, &target_board)
            {
                continue;
            }

            let top_pimc = ai_pimc.last_top_candidates().to_vec();
            let _ = ai_s1.search_with_ctx(&snap, ctx).unwrap();
            let top_s1 = ai_s1.last_top_candidates().to_vec();

            let find_sc = |list: &[(char, i16, i16, u8, bool, i64)], target: FastPlace| -> Option<i64> {
                for &(ch, ni, nj, rot, dh, sc) in list {
                    let c_idx = color_to_idx(ch.try_into().unwrap()) as u8;
                    if dh == target.did_hold && c_idx == target.color_idx
                        && ni == target.norm_i && nj == target.norm_j && rot == target.tf.2 as u8
                    {
                        return Some(sc);
                    }
                }
                None
            };
            let dk_pimc_sc = top_pimc.first().map_or(0, |x| x.5);
            let wr_pimc_sc = find_sc(&top_pimc, wr_fp).unwrap_or(dk_pimc_sc + 9999);
            let pimc_gap = wr_pimc_sc - dk_pimc_sc;

            let dk_s1_sc = find_sc(&top_s1, dk_fp).unwrap_or(0);
            let wr_s1_sc = find_sc(&top_s1, wr_fp).unwrap_or(0);
            let s1_gap = wr_s1_sc - dk_s1_sc;

            // 1-ply BC-4 score (after clear, before refill)
            let dk_rg = pl.lines_remaining_before.saturating_sub(dk_ds as u16);
            let wr_rg = pl.lines_remaining_before.saturating_sub(pl.garbage_lines_cleared_on_turn as u16);
            let dk_nh = if dk_fp.did_hold { Some(vis_q[0]) } else { hold0 };
            let wr_nh = if wr_fp.did_hold { Some(vis_q[0]) } else { hold0 };
            let dk_v1 = sm.evaluate_board_with_bag(&dk_b, dk_rg, dk_nh, bag_mask);
            let wr_v1 = sm.evaluate_board_with_bag(&target_board, wr_rg, wr_nh, bag_mask);
            let v1_gap = wr_v1 - dk_v1;

            // Bottom garbage hole before lock (to avoid adjacent duplicate on refill)
            let prev_hole = if root_board.garbage_rows > 0 {
                (!root_board.data[0] & 0x3FF).trailing_zeros() as usize
            } else {
                0
            }.min(9);

            // Run CRN legal Next-5 continuations (M=24 dual-horizon 6-ply & 12-ply beam-16)!
            let m_crn = 24usize;
            let mut rng = Rng(0x9E3779B97F4A7C15u64 ^ ((pl.placement_index as u64) << 17) ^ (pl.lines_remaining_before as u64));
            let mut sum_d_1ply = 0.0f64; // 6-ply delta
            let mut sum_d2_1ply = 0.0f64;
            let mut sum_d_b16 = 0.0f64;  // 12-ply delta
            let mut sum_d2_b16 = 0.0f64;

            for _w in 0..m_crn {
                let mut q_full = vis_q.clone();
                q_full.extend(gen_bag_stream(&mut rng, bag_mask, 40));
                let holes = gen_hole_stream(&mut rng, prev_hole, 24);

                // DK afterstate
                let mut b_dk = root_board;
                let mut h_dk = hold0;
                let mut qp_dk = 0usize;
                let mut rg_dk = pl.lines_remaining_before;
                let mut hp_dk = 0usize;
                apply_move(&fst, &mut b_dk, &mut h_dk, &q_full, &mut qp_dk, &mut rg_dk, &holes, &mut hp_dk, dk_fp);

                // WR afterstate
                let mut b_wr = root_board;
                let mut h_wr = hold0;
                let mut qp_wr = 0usize;
                let mut rg_wr = pl.lines_remaining_before;
                let mut hp_wr = 0usize;
                apply_move(&fst, &mut b_wr, &mut h_wr, &q_full, &mut qp_wr, &mut rg_wr, &holes, &mut hp_wr, wr_fp);

                let (dk6, dk12) = rollout_beam16_12ply(&fst, &sm, &mut ai_b16, b_dk, h_dk, &q_full, qp_dk, rg_dk, &holes, hp_dk);
                let (wr6, wr12) = rollout_beam16_12ply(&fst, &sm, &mut ai_b16, b_wr, h_wr, &q_full, qp_wr, rg_wr, &holes, hp_wr);
                let d6 = wr6 - dk6;
                let d12 = wr12 - dk12;
                sum_d_1ply += d6;
                sum_d2_1ply += d6 * d6;
                sum_d_b16 += d12;
                sum_d2_b16 += d12 * d12;
            }

            let mean_1ply = sum_d_1ply / (m_crn as f64);
            let se_1ply = ((sum_d2_1ply / (m_crn as f64) - mean_1ply * mean_1ply).max(0.0) / (m_crn as f64)).sqrt();
            let mean_b16 = sum_d_b16 / (m_crn as f64);
            let se_b16 = ((sum_d2_b16 / (m_crn as f64) - mean_b16 * mean_b16).max(0.0) / (m_crn as f64)).sqrt();

            let d_ds = pl.garbage_lines_cleared_on_turn as i32 - dk_ds as i32;
            let d_cells = stack_cells(&target_board) - stack_cells(&dk_b);
            let d_bump = bumpiness(&target_board) - bumpiness(&dk_b);

            let is_tie = pimc_gap <= 2;
            if is_tie {
                tie_n += 1;
                tie_sum_1ply += mean_1ply;
                tie_sum_b16 += mean_b16;
                if mean_b16 < 0.0 { tie_wr_wins_b16 += 1; }
                if s1_gap < 0 { tie_s1_agrees_wr += 1; }
                if v1_gap < 0 { tie_v1_agrees_wr += 1; }
                if d_cells < 0 { tie_cells_agrees_wr += 1; }
                if d_ds > 0 { tie_ds_agrees_wr += 1; }
            } else {
                nontie_n += 1;
                nontie_sum_1ply += mean_1ply;
                nontie_sum_b16 += mean_b16;
                if mean_b16 < 0.0 { nontie_wr_wins_b16 += 1; }
                if s1_gap < 0 { nontie_s1_agrees_wr += 1; }
                if v1_gap < 0 { nontie_v1_agrees_wr += 1; }
            }

            println!(
                "  step={:3} g={:2} {} | pimc={:+4}cp s1={:+4}cp v1={:+4}cp | hold(DK/WR)={}/{} ds={:+} cells={:+} bump={:+} | ΔL_6p={:+.2}±{:.2} ΔL_12p={:+.2}±{:.2}",
                pl.placement_index, pl.lines_remaining_before,
                if is_tie { "TIE " } else { "DIFF" },
                pimc_gap, s1_gap, v1_gap,
                u8::from(dk_fp.did_hold), u8::from(wr_fp.did_hold),
                d_ds, d_cells, d_bump,
                mean_1ply, se_1ply, mean_b16, se_b16
            );
            let _ = std::io::Write::flush(&mut std::io::stdout());
        }
    }

    println!("\n=== Step B Deep Summary ({:.1}s) ===", t0.elapsed().as_secs_f64());
    if tie_n > 0 {
        let n = tie_n as f64;
        println!(
            "  TIES (pimc_gap <= 2cp, n={}): mean ΔL_1ply(WR-DK)={:+.3} pcs | mean ΔL_b16(WR-DK)={:+.3} pcs | WR wins b16={}/{}",
            tie_n, tie_sum_1ply / n, tie_sum_b16 / n, tie_wr_wins_b16, tie_n
        );
        println!(
            "    Tie signals preferring WR: s1_sc={}/{} | v1_bc4={}/{} | lower_cells={}/{} | higher_ds={}/{}",
            tie_s1_agrees_wr, tie_n, tie_v1_agrees_wr, tie_n, tie_cells_agrees_wr, tie_n, tie_ds_agrees_wr, tie_n
        );
    }
    if nontie_n > 0 {
        let n = nontie_n as f64;
        println!(
            "  NON-TIES (pimc_gap > 2cp, n={}): mean ΔL_1ply(WR-DK)={:+.3} pcs | mean ΔL_b16(WR-DK)={:+.3} pcs | WR wins b16={}/{}",
            nontie_n, nontie_sum_1ply / n, nontie_sum_b16 / n, nontie_wr_wins_b16, nontie_n
        );
        println!(
            "    Non-tie signals preferring WR: s1_sc={}/{} | v1_bc4={}/{}",
            nontie_s1_agrees_wr, nontie_n, nontie_v1_agrees_wr, nontie_n
        );
    }
}
