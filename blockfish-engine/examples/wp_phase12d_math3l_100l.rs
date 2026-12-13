//! Phase 12D: Full 100L Paired Confirmation of `{d=2,3}`-Selected `d=3` Exact Math Local Expert
//! (`M0_Base` vs `M0_Math3L_MPC` vs `M0_Math3L_OpenLoop`).
//!
//! Fresh locked unseen seeds: `710001..=710016` (16 full 100L games; 8 shards × 2 seeds).
//!
//! Strict methodology:
//! 1. Trigger semantics match Phase 12C: run `{d=2, 3}` competition (`(3,0),(2,0),(3,1),(2,1),(3,2),(2,2)`)
//!    and ONLY take over when the winning multi-exit path has `cleared_d >= 3` (recording `d3_won`, `d2_won`, `no_path`).
//! 2. Strictly legal observable-state RNG: exit-scoring hole samples are seeded ONLY by hashing legal
//!    observable state `(board, hold, q[0..6], bag_mask)` — NEVER the hidden game seed.
//! 3. Live `Stacker` verification & safe fallback: before EVERY lock in both MPC and OpenLoop, verify
//!    live piece identity, actual vertical refill shift `u_shift`, ceiling bound, and reconstruct exact
//!    Official Jstris 180° `SD`-only `Vec<Input>` on the live `FastBoard`; on any mismatch, safely fall back to `M0_Base`.
//! 4. Measures true end-to-end 100L pieces (mean, min, left-tail), takeover lock %, fallback/abort counts, and true full-game CPU.

use std::collections::{HashMap, VecDeque};
use std::sync::{Arc, Mutex};
use std::time::Instant;

use block_stacker::{Config as BSConfig, Ruleset, Stacker};
use blockfish::ai::beam::{BeamConfig, GameContext};
use blockfish::ai::fast::{color_to_idx, FastBoard, FastOrient, FastShapeTable};
use blockfish::ai::spatial_val::SpatialValueModel;
use blockfish::ai::FastAI;
use blockfish::{Color, Input, StackerExt};

const BC4_PATH: &str = "models/spatial_bc4.txt";
const SEED_BASE: u64 = 710001;
const NUM_SEEDS: usize = 16;
const MATH_CPU_LIMIT_US: u64 = 50_000; // 50 ms budget per midgame call
const MATH_MAX_STATES: usize = 50_000;

fn thread_cpu_us() -> u64 {
    if let Ok(s) = std::fs::read_to_string("/proc/thread-self/stat") {
        if let Some(rp) = s.rfind(')') {
            let fields: Vec<&str> = s[rp + 2..].split_whitespace().collect();
            if fields.len() > 12 {
                let utime: u64 = fields[11].parse().unwrap_or(0);
                let stime: u64 = fields[12].parse().unwrap_or(0);
                return (utime + stime) * 10_000;
            }
        }
    }
    0
}

/// Hash ONLY strictly legal observable state (never uses hidden game seed!).
fn legal_obs_hash(b: &FastBoard, hold: u8, q6: &[u8], bag_mask: u8) -> u64 {
    let mut h: u64 = 0xCBF2_9CE4_8422_2325;
    let mix = |acc: &mut u64, v: u64| {
        *acc ^= v;
        *acc = acc.wrapping_mul(0x1000_0000_01B3);
    };
    mix(&mut h, b.rows as u64);
    mix(&mut h, b.garbage_rows as u64);
    for r in 0..(b.rows as usize) {
        mix(&mut h, b.data[r] as u64);
    }
    mix(&mut h, hold as u64);
    for &p in q6 {
        mix(&mut h, p as u64);
    }
    mix(&mut h, bag_mask as u64);
    h
}

#[derive(Clone)]
struct BagTracker {
    prev_len: usize,
    prev_tail: Vec<Color>,
    rem_mask: u8,
    initialized: bool,
}

impl BagTracker {
    fn new() -> Self {
        Self { prev_len: 0, prev_tail: Vec::new(), rem_mask: 0x7F, initialized: false }
    }
    fn consume(&mut self, c: Color) {
        let bit = 1u8 << color_to_idx(c);
        if (self.rem_mask & bit) != 0 {
            self.rem_mask &= !bit;
            if self.rem_mask == 0 {
                self.rem_mask = 0x7F;
            }
        } else {
            self.rem_mask = 0x7F & !bit;
        }
    }
    fn observe(&mut self, hold: Option<Color>, queue: &[Color]) -> u8 {
        if !self.initialized {
            self.initialized = true;
            if let Some(h) = hold {
                self.consume(h);
            }
            for &c in queue {
                self.consume(c);
            }
        } else if !queue.is_empty() {
            let max_ov = self.prev_tail.len().min(queue.len());
            let mut matched = 0usize;
            for ov in (1..=max_ov).rev() {
                if self.prev_tail[self.prev_tail.len() - ov..] == queue[..ov] {
                    matched = ov;
                    break;
                }
            }
            for &c in &queue[matched..] {
                self.consume(c);
            }
        }
        self.prev_len = queue.len();
        self.prev_tail = queue.to_vec();
        self.rem_mask
    }
}

struct ProdTable {
    can_clear: [[bool; 10]; 7],
}

impl ProdTable {
    fn from_fst(fst: &FastShapeTable) -> Self {
        let mut can_clear = [[false; 10]; 7];
        for p in 0..7usize {
            for r in 0..4usize {
                let o = &fst.shapes[p].orients[r];
                if o.row_masks[0].count_ones() != 1 {
                    continue;
                }
                let rel_hole = o.row_masks[0].trailing_zeros() as usize;
                let max_j = 10usize.saturating_sub(o.mat_cols as usize);
                for norm_j in 0..=max_j {
                    let h = norm_j + rel_hole;
                    if h < 10 {
                        can_clear[p][h] = true;
                    }
                }
            }
        }
        Self { can_clear }
    }
}

fn lb_source_dp(pt: &ProdTable, holes: &[u8], init_hold: Option<u8>, q: &[u8], k_max: usize) -> u8 {
    let g = holes.len();
    if g == 0 {
        return 0;
    }
    let max_t = k_max.min(q.len());
    let mut dp = vec![vec![vec![false; 8]; g + 1]; max_t + 1];
    let mut best = u8::MAX;
    if let Some(h0) = init_hold {
        dp[0][0][h0 as usize] = true;
        for t in 0..max_t {
            let cur = q[t] as usize;
            for d in 0..=g {
                for h in 0..7usize {
                    if !dp[t][d][h] {
                        continue;
                    }
                    if d == g {
                        best = best.min(t as u8);
                        continue;
                    }
                    let hole = holes[d] as usize;
                    dp[t + 1][d][h] = true;
                    if pt.can_clear[cur][hole] {
                        dp[t + 1][d + 1][h] = true;
                        if d + 1 == g {
                            best = best.min((t + 1) as u8);
                        }
                    }
                    dp[t + 1][d][cur] = true;
                    if pt.can_clear[h][hole] {
                        dp[t + 1][d + 1][cur] = true;
                        if d + 1 == g {
                            best = best.min((t + 1) as u8);
                        }
                    }
                }
            }
        }
    }
    if best as usize <= k_max { best } else { u8::MAX }
}

fn geom_cell_key(o: &FastOrient, norm_i: i16, norm_j: i16) -> u64 {
    let mut cells: [u16; 4] = [0; 4];
    let mut idx = 0usize;
    for r in 0..(o.mat_rows as usize) {
        let mask = o.row_masks[r];
        for c in 0..4usize {
            if (mask & (1u16 << c)) != 0 && idx < 4 {
                let y = (norm_i as u16) + (r as u16);
                let x = (norm_j as u16) + (c as u16);
                cells[idx] = y * 10 + x;
                idx += 1;
            }
        }
    }
    cells.sort_unstable();
    (cells[0] as u64)
        | ((cells[1] as u64) << 16)
        | ((cells[2] as u64) << 32)
        | ((cells[3] as u64) << 48)
}

#[derive(Clone, Copy)]
struct GeomMove {
    piece: u8,
    did_hold: bool,
    orient_r: u8,
    norm_i: i16,
    norm_j: i16,
    cell_key: u64,
    ds: u8,
}

fn gen_geom_placements(
    fst: &FastShapeTable,
    board: &FastBoard,
    piece: u8,
    did_hold: bool,
    productive_only: bool,
    u_spawned: u8,
    out: &mut Vec<GeomMove>,
) {
    let shape = &fst.shapes[piece as usize];
    let g = board.garbage_rows as usize;
    let top_hole_col = if g > 0 {
        (!board.data[g - 1] & 0x3FF).trailing_zeros() as i16
    } else {
        -1
    };
    let max_h_allow = 20i16 - (u_spawned as i16);
    if max_h_allow <= 0 {
        return;
    }
    let max_norm_i = (board.rows as i16).min(max_h_allow);
    let mut seen_masks: [u64; 256] = [0; 256];
    let mut n_seen = 0usize;

    for r in 0..4usize {
        let o = &shape.orients[r];
        if productive_only && o.row_masks[0].count_ones() != 1 {
            continue;
        }
        let j_max = 10 - (o.mat_cols as i16);
        let (i_lo, i_hi) = if productive_only && g > 0 {
            let tg = (g - 1) as i16;
            (tg, tg)
        } else {
            (0i16, max_norm_i)
        };
        for norm_i in i_lo..=i_hi {
            let (j_lo, j_hi) = if productive_only && g > 0 {
                let rel = o.row_masks[0].trailing_zeros() as i16;
                let nj = top_hole_col - rel;
                if nj < 0 || nj > j_max {
                    continue;
                }
                (nj, nj)
            } else {
                (0i16, j_max)
            };
            for norm_j in j_lo..=j_hi {
                let i0 = norm_i - o.offset.0;
                let j0 = norm_j - o.offset.1;
                if shape.intersects(board, i0, j0, r) {
                    continue;
                }
                if !shape.intersects(board, i0 - 1, j0, r) {
                    continue;
                }
                if norm_i + (o.mat_rows as i16) + (u_spawned as i16) > 20 {
                    continue;
                }
                let ck = geom_cell_key(o, norm_i, norm_j);
                let mut dup = false;
                for si in 0..n_seen {
                    if seen_masks[si] == ck {
                        dup = true;
                        break;
                    }
                }
                if dup {
                    continue;
                }
                if n_seen < seen_masks.len() {
                    seen_masks[n_seen] = ck;
                    n_seen += 1;
                }
                let ds = if g > 0 && norm_i == (g - 1) as i16 && o.row_masks[0].count_ones() == 1 {
                    let rel = o.row_masks[0].trailing_zeros() as i16;
                    u8::from(norm_j + rel == top_hole_col)
                } else {
                    0
                };
                if productive_only && ds == 0 {
                    continue;
                }
                out.push(GeomMove {
                    piece,
                    did_hold,
                    orient_r: r as u8,
                    norm_i,
                    norm_j,
                    cell_key: ck,
                    ds,
                });
            }
        }
    }
}

fn bfs_reach_official_180(
    fst: &FastShapeTable,
    board: &FastBoard,
    gm: &GeomMove,
    u_spawned: u8,
    sd_only: bool,
) -> Option<Vec<Input>> {
    let shape = &fst.shapes[gm.piece as usize];
    let mut spawn_i: i16 = 19 - (u_spawned as i16);
    let spawn_j: i16 = 3;
    let spawn_r: usize = 0;
    if shape.intersects(board, spawn_i, spawn_j, spawn_r) {
        if !shape.intersects(board, spawn_i + 1, spawn_j, spawn_r) {
            spawn_i += 1;
        } else {
            return None;
        }
    }
    const H: usize = 28;
    const W: usize = 16;
    let encode = |i: i16, j: i16, r: usize| -> Option<usize> {
        let ii = i + 4;
        let jj = j + 3;
        if ii < 0 || ii >= H as i16 || jj < 0 || jj >= W as i16 {
            return None;
        }
        Some(((ii as usize) * W + (jj as usize)) * 4 + r)
    };
    let mut parent: Vec<(u32, u8)> = vec![(u32::MAX, 0); H * W * 4];
    let mut q: VecDeque<(i16, i16, usize, usize)> = VecDeque::with_capacity(256);
    let s_idx = encode(spawn_i, spawn_j, spawn_r)?;
    parent[s_idx] = (s_idx as u32, 0);
    q.push_back((spawn_i, spawn_j, spawn_r, s_idx));

    let reconstruct = |mut cur_idx: usize, parent: &[(u32, u8)], did_hold: bool| -> Vec<Input> {
        let mut rev = Vec::new();
        while cur_idx != s_idx {
            let (p_idx, act) = parent[cur_idx];
            match act {
                1 => rev.push(Input::Left),
                2 => rev.push(Input::Right),
                3 => rev.push(Input::SD),
                4 => rev.push(Input::CW),
                5 => rev.push(Input::CCW),
                6 => rev.push(Input::Rot180),
                _ => {}
            }
            cur_idx = p_idx as usize;
        }
        rev.reverse();
        let mut out = Vec::with_capacity(rev.len() + 2);
        if did_hold {
            out.push(Input::Hold);
        }
        out.extend(rev);
        out.push(Input::HD);
        out
    };

    while let Some((i, j, r, cur_idx)) = q.pop_front() {
        let o = &shape.orients[r];
        if shape.intersects(board, i - 1, j, r) {
            let ni = i + o.offset.0;
            let nj = j + o.offset.1;
            if geom_cell_key(o, ni, nj) == gm.cell_key {
                return Some(reconstruct(cur_idx, &parent, gm.did_hold));
            }
        }
        for &(di, dj, act) in &[(0i16, -1i16, 1u8), (0, 1, 2)] {
            let ni = i + di;
            let nj = j + dj;
            if !shape.intersects(board, ni, nj, r) {
                if let Some(n_idx) = encode(ni, nj, r) {
                    if parent[n_idx].0 == u32::MAX {
                        parent[n_idx] = (cur_idx as u32, act);
                        q.push_back((ni, nj, r, n_idx));
                    }
                }
            }
        }
        if sd_only {
            let mut di = i;
            while !shape.intersects(board, di - 1, j, r) {
                di -= 1;
            }
            if di != i {
                if let Some(n_idx) = encode(di, j, r) {
                    if parent[n_idx].0 == u32::MAX {
                        parent[n_idx] = (cur_idx as u32, 3);
                        q.push_back((di, j, r, n_idx));
                    }
                }
            }
        } else if !shape.intersects(board, i - 1, j, r) {
            if let Some(n_idx) = encode(i - 1, j, r) {
                if parent[n_idx].0 == u32::MAX {
                    parent[n_idx] = (cur_idx as u32, 3);
                    q.push_back((i - 1, j, r, n_idx));
                }
            }
        }
        let rot_specs: [(usize, &[(i16, i16)], u8); 3] = [
            ((r + 1) & 3, &o.kicks_cw[..(o.n_kicks_cw as usize)], 4),
            ((r + 3) & 3, &o.kicks_ccw[..(o.n_kicks_ccw as usize)], 5),
            ((r + 2) & 3, &o.kicks_180[..(o.n_kicks_180 as usize)], 6),
        ];
        for (nr, kicks, act) in rot_specs {
            for &(ki, kj) in kicks {
                let ni = i + ki;
                let nj = j + kj;
                if !shape.intersects(board, ni, nj, nr) {
                    if let Some(n_idx) = encode(ni, nj, nr) {
                        if parent[n_idx].0 == u32::MAX {
                            parent[n_idx] = (cur_idx as u32, act);
                            q.push_back((ni, nj, nr, n_idx));
                        }
                    }
                    break;
                }
            }
        }
    }
    None
}

fn push_deterministic_garbage(b: &mut FastBoard, holes: &[u16], hole_cursor: &mut usize, count: usize) -> bool {
    if count == 0 {
        return true;
    }
    if (b.rows as usize) + count > 24 {
        return false;
    }
    for r in (0..(b.rows as usize)).rev() {
        b.data[r + count] = b.data[r];
    }
    for k in 0..count {
        let h = holes[*hole_cursor % holes.len()];
        *hole_cursor += 1;
        b.data[count - 1 - k] = 0xFC00 | (0x3FF & !(1u16 << h));
    }
    b.rows += count as u8;
    b.garbage_rows += count as u8;
    b.rows < 20
}

fn score_midgame_exit(
    sm: &SpatialValueModel,
    exit_b: &FastBoard,
    exit_hold: Option<u8>,
    q: &[u8],
    exit_qc: usize,
    bag_mask: u8,
    cleared_d: u8,
    b_pcs: u8,
    u_spawned: u8,
    pre_holes: &[[u16; 32]; 4],
) -> i64 {
    let r_eff = 53u16.saturating_sub(cleared_d as u16).max(20);
    let mut avail_mask = 0u8;
    let rem_q = q.len().saturating_sub(exit_qc);
    for &p in &q[exit_qc..q.len().min(exit_qc + 5)] {
        avail_mask |= 1u8 << p;
    }
    if rem_q < 5 {
        avail_mask |= bag_mask;
    }
    if u_spawned == 0 {
        return (b_pcs as i64) * 100
            + sm.evaluate_board_with_bag(exit_b, r_eff, exit_hold, avail_mask);
    }
    let mut sum = 0i64;
    for w in 0..4 {
        let mut b_sim = *exit_b;
        let mut hc = 0usize;
        if !push_deterministic_garbage(&mut b_sim, &pre_holes[w], &mut hc, u_spawned as usize) {
            sum += 5_000_000;
        } else {
            sum += sm.evaluate_board_with_bag(&b_sim, r_eff, exit_hold, avail_mask);
        }
    }
    (b_pcs as i64) * 100 + (sum / 4)
}

#[derive(Hash, Eq, PartialEq, Clone, Copy)]
struct MidKey {
    board: FastBoard,
    held: Option<u8>,
    qc: u8,
    u_spawned: u8,
}

#[derive(Clone)]
struct CertifiedPath {
    score: i64,
    cleared_d: u8,
    moves: Vec<GeomMove>,
}

struct MathPathCtx<'a> {
    fst: &'a FastShapeTable,
    pt: &'a ProdTable,
    sm: &'a SpatialValueModel,
    q: &'a [u8],
    bag_mask: u8,
    pre_holes: &'a [[u16; 32]; 4],
    t0: u64,
    aborted: bool,
    nodes: usize,
    visited: HashMap<(MidKey, u8, u8), ()>,
    best_path: Option<CertifiedPath>,
}

fn path_enum_dfs(
    ctx: &mut MathPathCtx,
    board: &FastBoard,
    held: Option<u8>,
    qc: usize,
    d_rem: u8,
    z_rem: u8,
    cleared_d: u8,
    u_spawned: u8,
    path: &mut Vec<(FastBoard, u8, GeomMove)>,
) {
    if ctx.aborted {
        return;
    }
    if (ctx.nodes & 511) == 0 {
        if thread_cpu_us().saturating_sub(ctx.t0) >= MATH_CPU_LIMIT_US
            || ctx.visited.len() >= MATH_MAX_STATES
        {
            ctx.aborted = true;
            return;
        }
    }
    if d_rem == 0 {
        // Verify SD-only Official 180° physical reachability for every step `1..path.len()`
        for &(ref sb, su, ref gm) in path.iter().skip(1) {
            if bfs_reach_official_180(ctx.fst, sb, gm, su, true).is_none() {
                return;
            }
        }
        let b_pcs = path.len() as u8;
        let sc = score_midgame_exit(
            ctx.sm, board, held, ctx.q, qc, ctx.bag_mask, cleared_d, b_pcs, u_spawned, ctx.pre_holes,
        );
        let better = match ctx.best_path {
            None => true,
            Some(ref bp) => sc < bp.score,
        };
        if better {
            ctx.best_path = Some(CertifiedPath {
                score: sc,
                cleared_d,
                moves: path.iter().map(|x| x.2).collect(),
            });
        }
        return;
    }
    let rem_g = board.garbage_rows as usize;
    if rem_g < d_rem as usize {
        return;
    }
    let mut holes = [0u8; 4];
    for i in 0..(d_rem as usize) {
        let row = rem_g - 1 - i;
        holes[i] = (!board.data[row] & 0x3FF).trailing_zeros() as u8;
    }
    let max_locks = (d_rem as usize) + (z_rem as usize);
    let lb = lb_source_dp(ctx.pt, &holes[..(d_rem as usize)], held, &ctx.q[qc..], max_locks);
    if (lb as usize) > max_locks {
        return;
    }

    let mk = MidKey { board: *board, held, qc: qc as u8, u_spawned };
    if ctx.visited.contains_key(&(mk, d_rem, z_rem)) {
        return;
    }
    ctx.visited.insert((mk, d_rem, z_rem), ());

    ctx.nodes += 1;
    let productive_only = z_rem == 0;
    let mut moves: Vec<GeomMove> = Vec::with_capacity(64);
    if let Some(h) = held {
        if qc < ctx.q.len() {
            let cur = ctx.q[qc];
            gen_geom_placements(ctx.fst, board, cur, false, productive_only, u_spawned, &mut moves);
            if h != cur {
                gen_geom_placements(ctx.fst, board, h, true, productive_only, u_spawned, &mut moves);
            }
        }
    }
    moves.sort_unstable_by_key(|m| (u8::from(m.ds == 0), m.norm_i));

    for gm in moves {
        let mut b2 = *board;
        let o = &ctx.fst.shapes[gm.piece as usize].orients[gm.orient_r as usize];
        let (lines, ds, _) = b2.place_and_sift(o, gm.norm_i, gm.norm_j);
        let g_eff_after = (b2.garbage_rows as usize) + (u_spawned as usize);
        let add_u = if lines == 0 {
            9usize.saturating_sub(g_eff_after) as u8
        } else if ds > 0 && g_eff_after < 3 {
            1u8
        } else {
            0u8
        };
        let new_u = u_spawned.saturating_add(add_u);
        if (b2.rows as usize) + (new_u as usize) >= 20 {
            continue;
        }
        let ds_u8 = ds.min(d_rem);
        let new_d_rem = d_rem - ds_u8;
        let new_z = if ds > 0 {
            z_rem
        } else {
            if z_rem == 0 {
                continue;
            }
            z_rem - 1
        };
        let (new_held, next_qc) = if gm.did_hold {
            (Some(ctx.q[qc]), qc + 1)
        } else {
            (held, qc + 1)
        };
        path.push((*board, u_spawned, gm));
        path_enum_dfs(
            ctx, &b2, new_held, next_qc, new_d_rem, new_z,
            cleared_d + (ds as u8), new_u, path,
        );
        path.pop();
        if ctx.aborted {
            return;
        }
    }
}

/// Runs `{d=2, 3}` competition using ONLY legal observable-state hash for CRN exit scoring.
fn find_best_d23_path_legal(
    fst: &FastShapeTable,
    pt: &ProdTable,
    sm: &SpatialValueModel,
    board: &FastBoard,
    hold: u8,
    q: &[u8],
    bag_mask: u8,
    k_win: usize,
) -> (Option<CertifiedPath>, f64) {
    let t0 = thread_cpu_us();
    let obs_h = legal_obs_hash(board, hold, &q[..q.len().min(6)], bag_mask);
    let prev_h0 = if board.garbage_rows > 0 {
        Some((!board.data[0] & 0x3FF).trailing_zeros() as u16)
    } else {
        None
    };
    let mut pre_holes = [[0u16; 32]; 4];
    for w in 0..4 {
        let mut rng = obs_h
            .wrapping_add(((w as u64) + 1).wrapping_mul(0x9E37_79B9_7F4A_7C15))
            .wrapping_mul(6364136223846793005)
            .wrapping_add(1442695040888963407);
        let mut prev = prev_h0;
        for j in 0..32 {
            let h = FastBoard::sample_jstris_hole(prev, &mut rng);
            pre_holes[w][j] = h;
            prev = Some(h);
        }
    }

    let mut ctx = MathPathCtx {
        fst,
        pt,
        sm,
        q: &q[..q.len().min(k_win + 1)],
        bag_mask,
        pre_holes: &pre_holes,
        t0,
        aborted: false,
        nodes: 0,
        visited: HashMap::new(),
        best_path: None,
    };

    let mut root_moves: Vec<GeomMove> = Vec::with_capacity(64);
    if !ctx.q.is_empty() {
        let cur = ctx.q[0];
        gen_geom_placements(fst, board, cur, false, false, 0, &mut root_moves);
        if hold != cur {
            gen_geom_placements(fst, board, hold, true, false, 0, &mut root_moves);
        }
    }
    let mut legal_roots: Vec<GeomMove> = root_moves
        .into_iter()
        .filter(|gm| bfs_reach_official_180(fst, board, gm, 0, true).is_some())
        .collect();
    legal_roots.sort_unstable_by_key(|m| (u8::from(m.ds == 0), m.norm_i));

    // Exact 12C `{d=2, 3}` competition: ONLY take over when `d=3` wins over `d=2`!
    let specs: [(u8, u8); 6] = [(3, 0), (2, 0), (3, 1), (2, 1), (3, 2), (2, 2)];
    let g_vis = board.garbage_rows;
    let mut path = Vec::with_capacity(8);

    for &(d_tgt, z_tgt) in &specs {
        if ctx.aborted {
            break;
        }
        if d_tgt > g_vis || (d_tgt as usize) + (z_tgt as usize) > k_win {
            continue;
        }
        for &gm in &legal_roots {
            if ctx.aborted {
                break;
            }
            if z_tgt == 0 && gm.ds == 0 {
                continue;
            }
            let mut b2 = *board;
            let o = &fst.shapes[gm.piece as usize].orients[gm.orient_r as usize];
            let (lines, ds, _) = b2.place_and_sift(o, gm.norm_i, gm.norm_j);
            let g_after = b2.garbage_rows as usize;
            let add_u = if lines == 0 {
                9usize.saturating_sub(g_after) as u8
            } else if ds > 0 && g_after < 3 {
                1u8
            } else {
                0u8
            };
            if (b2.rows as usize) + (add_u as usize) >= 20 {
                continue;
            }
            let ds_u8 = ds.min(d_tgt);
            let new_d_rem = d_tgt - ds_u8;
            let new_z = if ds > 0 { z_tgt } else { z_tgt - 1 };
            let (new_held, next_qc) = if gm.did_hold { (Some(ctx.q[0]), 1) } else { (Some(hold), 1) };
            path.clear();
            path.push((*board, 0, gm));
            path_enum_dfs(
                &mut ctx, &b2, new_held, next_qc, new_d_rem, new_z,
                ds as u8, add_u, &mut path,
            );
        }
    }

    let cpu_ms = (thread_cpu_us().saturating_sub(t0) as f64) / 1000.0;
    (ctx.best_path, cpu_ms)
}

fn build_m0_cfg(sm: Arc<SpatialValueModel>) -> BeamConfig {
    let mut cfg = BeamConfig::default();
    cfg.beam_width = 80;
    cfg.max_per_root = 16;
    cfg.rollout_top_k = 0;
    cfg.rollout_horizon = 0;
    cfg.rollout_samples = 0;
    cfg.rerank_roots = 0;
    cfg.pimc_worlds = 0;
    cfg.pimc_horizon = 0;
    cfg.root_pimc_prescreen_worlds = 0;
    cfg.root_pimc_worlds = 16;
    cfg.root_pimc_horizon = 10;
    cfg.root_pimc_roots = 32;
    cfg.root_pimc_fine_roots = 10;
    cfg.root_pimc_width = 36;
    cfg.root_pimc_margin = 500;
    cfg.root_pimc_weight_pct = 100;
    cfg.bag_det_extend = true;
    cfg.fog_spawn = false;
    cfg.endgame_solver = true;
    cfg.endgame_wide = true;
    cfg.simulate_cheese_spawn = true;
    cfg.spatial_model = Some(sm);
    cfg.exact_mlp_bound = true;
    cfg.jstris_official_rules = true;
    cfg.no_hallucinated_goal = true;
    cfg.root_pimc_cvar_pct = 25;
    cfg.decouple_crn_seed_from_r = true;
    cfg
}

struct ArmStats {
    ok: u8,
    pcs: usize,
    math_locks: usize,
    bc4_locks: usize,
    d3_won: usize,
    d2_won: usize,
    no_path: usize,
    safety_aborts: usize,
    math_cpu_s: f64,
    tot_cpu_s: f64,
}

/// mode: 0 = M0_Base, 1 = M0_Math3L_MPC, 2 = M0_Math3L_OpenLoop
fn play_100l(
    seed: u64,
    mode: u8,
    fst: &FastShapeTable,
    pt: &ProdTable,
    sm: &SpatialValueModel,
    ai: &mut FastAI,
) -> ArmStats {
    let t0 = thread_cpu_us();
    let mut st = Stacker::new(Ruleset::jstris_180().into(), BSConfig::jstris_100l(Some(seed)));
    let mut tr = BagTracker::new();
    let mut ds_tot = 0usize;
    let mut pcs = 0usize;
    let mut math_locks = 0usize;
    let mut bc4_locks = 0usize;
    let mut d3_won = 0usize;
    let mut d2_won = 0usize;
    let mut no_path = 0usize;
    let mut safety_aborts = 0usize;
    let mut math_cpu_ms = 0.0f64;

    while ds_tot < 100 && !st.is_top_out() && st.current_piece_type().is_some() && pcs < 320 {
        let rem_g = 100 - ds_tot;
        let g_vis = st.garbage_rows();
        let snap = st.snapshot().unwrap();
        assert_eq!(snap.queue.len(), 6, "strict legal Next-5 violation");
        let bm = tr.observe(snap.hold, &snap.queue);

        let mut math_handled = false;
        if mode > 0 && rem_g > 9 && g_vis >= 3 {
            if let Some(h_col) = snap.hold {
                let fb = FastBoard::from_basic_matrix(&snap.matrix, g_vis as u16);
                let hold_u8 = color_to_idx(h_col) as u8;
                let mut q: Vec<u8> = snap.queue.iter().map(|&c| color_to_idx(c) as u8).collect();
                let mut k_win = q.len();
                if bm.count_ones() == 1 {
                    q.push(bm.trailing_zeros() as u8);
                    k_win += 1;
                }
                let (cp_opt, m_ms) = find_best_d23_path_legal(fst, pt, sm, &fb, hold_u8, &q, bm, k_win);
                math_cpu_ms += m_ms;

                match cp_opt {
                    None => no_path += 1,
                    Some(cp) if cp.cleared_d < 3 => d2_won += 1,
                    Some(cp) => {
                        d3_won += 1;
                        let steps_to_run = if mode == 1 { 1 } else { cp.moves.len() };
                        let mut expected_known_g = g_vis as i16;
                        for step_i in 0..steps_to_run {
                            if ds_tot >= 100 || st.is_top_out() || st.current_piece_type().is_none() {
                                break;
                            }
                            let live_snap = st.snapshot().unwrap();
                            if step_i > 0 {
                                // Keep live BagTracker synchronized on every OpenLoop step!
                                let _ = tr.observe(live_snap.hold, &live_snap.queue);
                            }
                            let live_g = st.garbage_rows() as i16;
                            let u_shift = live_g - expected_known_g;
                            if u_shift < 0 {
                                safety_aborts += 1;
                                break;
                            }
                            let gm = cp.moves[step_i];
                            // Verify live piece matches planned piece!
                            let expected_live_p = if gm.did_hold {
                                live_snap.hold.map(|c| color_to_idx(c) as u8)
                            } else {
                                live_snap.queue.first().map(|&c| color_to_idx(c) as u8)
                            };
                            if expected_live_p != Some(gm.piece) {
                                safety_aborts += 1;
                                break;
                            }
                            let live_fb = FastBoard::from_basic_matrix(&live_snap.matrix, live_g as u16);
                            let adj_i = gm.norm_i + u_shift;
                            let o = &fst.shapes[gm.piece as usize].orients[gm.orient_r as usize];
                            if adj_i < 0 || adj_i + (o.mat_rows as i16) > 20 {
                                safety_aborts += 1;
                                break;
                            }
                            let adj_gm = GeomMove {
                                piece: gm.piece,
                                did_hold: gm.did_hold,
                                orient_r: gm.orient_r,
                                norm_i: adj_i,
                                norm_j: gm.norm_j,
                                cell_key: geom_cell_key(o, adj_i, gm.norm_j),
                                ds: gm.ds,
                            };
                            let mut mv = match bfs_reach_official_180(fst, &live_fb, &adj_gm, 0, true) {
                                Some(inps) => inps,
                                None => {
                                    safety_aborts += 1;
                                    break;
                                }
                            };
                            assert_eq!(mv.pop(), Some(Input::HD));
                            st.run(mv);
                            let (_, ds) = st.hard_drop();
                            pcs += 1;
                            math_locks += 1;
                            ds_tot += ds;
                            expected_known_g -= ds as i16;
                            math_handled = true;
                        }
                    }
                }
            }
        }

        if math_handled {
            continue;
        }

        let r_model = if rem_g <= 9 && rem_g == g_vis { rem_g as u16 } else { 53u16 };
        let ctx = GameContext {
            garbage_rows: Some(g_vis as u16),
            remaining_garbage: Some(r_model),
            next_bag_mask: Some(bm),
        };
        let mut mv = match ai.search_with_ctx(&snap, ctx) {
            Some(r) => r.inputs,
            None => break,
        };
        assert_eq!(mv.pop(), Some(Input::HD));
        st.run(mv);
        let (_, ds) = st.hard_drop();
        pcs += 1;
        bc4_locks += 1;
        ds_tot += ds;
    }

    let ok = u8::from(ds_tot == 100 && !st.is_top_out());
    let tot_cpu_s = (thread_cpu_us().saturating_sub(t0) as f64) / 1_000_000.0;
    ArmStats {
        ok, pcs, math_locks, bc4_locks, d3_won, d2_won, no_path, safety_aborts,
        math_cpu_s: math_cpu_ms / 1000.0,
        tot_cpu_s,
    }
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let start_idx: usize = args.get(1).and_then(|s| s.parse().ok()).unwrap_or(0);
    let count: usize = args.get(2).and_then(|s| s.parse().ok()).unwrap_or(NUM_SEEDS);
    let threads: usize = args.get(3).and_then(|s| s.parse().ok()).unwrap_or(2);

    let fst = FastShapeTable::jstris_180();
    let pt = ProdTable::from_fst(&fst);

    let mut sm = SpatialValueModel::load_from_file(BC4_PATH).expect("load BC-4");
    sm.prepare_fast();
    let sm_arc = Arc::new(sm);

    let seeds: Vec<u64> = (start_idx..(start_idx + count).min(NUM_SEEDS))
        .map(|i| SEED_BASE + i as u64)
        .collect();

    let out_rows: Arc<Mutex<Vec<String>>> = Arc::new(Mutex::new(Vec::new()));
    let next_i = std::sync::atomic::AtomicUsize::new(0);

    std::thread::scope(|s| {
        for _ in 0..threads.max(1).min(seeds.len().max(1)) {
            let sm_ref = Arc::clone(&sm_arc);
            let fst_ref = &fst;
            let pt_ref = &pt;
            let seeds_ref = seeds.as_slice();
            let or = Arc::clone(&out_rows);
            let ni = &next_i;
            s.spawn(move || {
                let mut ai = FastAI::new(build_m0_cfg(Arc::clone(&sm_ref)));
                loop {
                    let idx = ni.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
                    if idx >= seeds_ref.len() {
                        break;
                    }
                    let sd = seeds_ref[idx];
                    let t_w = Instant::now();
                    let b = play_100l(sd, 0, fst_ref, pt_ref, &sm_ref, &mut ai);
                    let mpc = play_100l(sd, 1, fst_ref, pt_ref, &sm_ref, &mut ai);
                    let ol = play_100l(sd, 2, fst_ref, pt_ref, &sm_ref, &mut ai);
                    or.lock().unwrap().push(format!(
                        "ROW,{},{},{},{:.1},{},{},{},{},{},{},{},{},{:.1},{:.1},{},{},{},{},{},{},{},{},{:.1},{:.1},{:.1}",
                        sd,
                        b.ok, b.pcs, b.tot_cpu_s,
                        mpc.ok, mpc.pcs, (mpc.pcs as i64) - (b.pcs as i64),
                        mpc.math_locks, mpc.d3_won, mpc.d2_won, mpc.no_path, mpc.safety_aborts,
                        mpc.math_cpu_s, mpc.tot_cpu_s,
                        ol.ok, ol.pcs, (ol.pcs as i64) - (b.pcs as i64),
                        ol.math_locks, ol.d3_won, ol.d2_won, ol.no_path, ol.safety_aborts,
                        ol.math_cpu_s, ol.tot_cpu_s,
                        t_w.elapsed().as_secs_f64()
                    ));
                }
            });
        }
    });

    println!("HDR,seed,base_ok,base_pcs,base_cpu_s,mpc_ok,mpc_pcs,mpc_delta,mpc_math_locks,mpc_d3,mpc_d2,mpc_nopath,mpc_aborts,mpc_math_s,mpc_cpu_s,ol_ok,ol_pcs,ol_delta,ol_math_locks,ol_d3,ol_d2,ol_nopath,ol_aborts,ol_math_s,ol_cpu_s,wall_s");
    let mut rs = out_rows.lock().unwrap();
    rs.sort();
    for r in rs.iter() {
        println!("{}", r);
    }
}
