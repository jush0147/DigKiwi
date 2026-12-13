//! Phase 11A (E7): Real 100L Exact Small-Domain Endgame Challenger (`1-6L`) + Separate Safe Early-Stop Audit.
//!
//! Strict methodology:
//! - Fresh locked unseen seeds: `650001..=650016` (16 seeds; NEVER reuses `430001..=430016`).
//! - Strict legal Next-5 (`queue.len() == 6`), live `BagTracker`, Official Jstris 180° `block_stacker::Stacker`.
//! - Exact solver upgrades:
//!   1. TT-clean layer restart (`restart_layer`): whenever delayed physical verification bans an unreachable
//!      edge, unwind immediately without writing TT, clear `failed_max_z`, keep `banned_edges`, and restart layer `b`.
//!   2. Official Jstris §2.4 ceiling guard (`ceiling_touched`): refuses `PROVED_UNSAT` or TT caching if any
//!      grounded lock touches `y >= 20` (`norm_i + mat_rows > 20` or `b2.rows >= 20`).
//!   3. Strict `!st.is_top_out()` check BEFORE `ds_tot >= target_g` on every independent `Stacker` replay.
//! - Clean separation of **Exact Challenger** (plays every 100L game to full completion) vs
//!   **Safe Early-Stop** (measured separately offline on the exact same trajectories for `B_target in {161,170,175,180,185}`).

use std::collections::{HashMap, HashSet, VecDeque};
use std::sync::{Arc, Mutex};
use std::time::Instant;

use block_stacker::{Config as BSConfig, Ruleset, Stacker};
use blockfish::ai::beam::{BeamConfig, GameContext};
use blockfish::ai::fast::{color_to_idx, FastBoard, FastOrient, FastShapeTable};
use blockfish::ai::spatial_val::SpatialValueModel;
use blockfish::ai::FastAI;
use blockfish::{Color, Input, StackerExt};

const BC4_PATH: &str = "models/spatial_bc4.txt";
const EXACT_CPU_LIMIT_US: u64 = 500_000; // 500 ms per move cap (strictly safe for live 100L)
const EXACT_MAX_TT_STATES: usize = 200_000;
const SEED_BASE: u64 = 650001;
const NUM_SEEDS: usize = 16;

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

impl Clone for BagTracker {
    fn clone(&self) -> Self {
        Self {
            prev_len: self.prev_len,
            prev_tail: self.prev_tail.clone(),
            rem_mask: self.rem_mask,
            initialized: self.initialized,
        }
    }
}

/// §8.2 Productive Direct-Clear Table verified from `FastShapeTable::jstris_180()`.
struct ProdTable {
    can_clear: [[bool; 10]; 7],
}

impl ProdTable {
    fn from_fst(fst: &FastShapeTable) -> Self {
        let mut can_clear = [[false; 10]; 7];
        for p in 0..7usize {
            let mut seen_masks = Vec::new();
            for r in 0..4usize {
                let o = &fst.shapes[p].orients[r];
                if o.row_masks[0].count_ones() != 1 {
                    continue;
                }
                let sig = (o.mat_rows, o.mat_cols, o.row_masks);
                if !seen_masks.contains(&sig) {
                    seen_masks.push(sig);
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

/// §9.2 Admissible Source-Hold-Hole DP lower bound `LB_src`.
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
    } else {
        dp[0][0][7] = true;
        for t in 0..max_t {
            let cur = q[t] as usize;
            for d in 0..=g {
                if dp[t][d][7] {
                    if d == g {
                        best = best.min(t as u8);
                    } else {
                        let hole = holes[d] as usize;
                        dp[t + 1][d][7] = true;
                        if pt.can_clear[cur][hole] {
                            dp[t + 1][d + 1][7] = true;
                            if d + 1 == g {
                                best = best.min((t + 1) as u8);
                            }
                        }
                        if t + 1 < max_t {
                            let nxt = q[t + 1] as usize;
                            let nt = t + 2;
                            if nt <= max_t {
                                dp[nt][d][cur] = true;
                                if pt.can_clear[nxt][hole] {
                                    dp[nt][d + 1][cur] = true;
                                    if d + 1 == g {
                                        best = best.min((nt - 1) as u8);
                                    }
                                }
                            }
                        }
                    }
                }
                for h in 0..7usize {
                    if !dp[t][d][h] {
                        continue;
                    }
                    if d == g {
                        best = best.min((t.saturating_sub(1)) as u8);
                        continue;
                    }
                    let hole = holes[d] as usize;
                    dp[t + 1][d][h] = true;
                    if pt.can_clear[cur][hole] {
                        dp[t + 1][d + 1][h] = true;
                        if d + 1 == g {
                            best = best.min(t as u8);
                        }
                    }
                    dp[t + 1][d][cur] = true;
                    if pt.can_clear[h][hole] {
                        dp[t + 1][d + 1][cur] = true;
                        if d + 1 == g {
                            best = best.min(t as u8);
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
    ceiling_touched: &mut bool,
    out: &mut Vec<GeomMove>,
) {
    let shape = &fst.shapes[piece as usize];
    let g = board.garbage_rows as usize;
    let top_hole_col = if g > 0 {
        (!board.data[g - 1] & 0x3FF).trailing_zeros() as i16
    } else {
        -1
    };
    let max_norm_i = (board.rows as i16).min(20);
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
                if norm_i + (o.mat_rows as i16) > 20 {
                    *ceiling_touched = true;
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
    sd_only: bool,
) -> Option<Vec<Input>> {
    let shape = &fst.shapes[gm.piece as usize];
    let mut spawn_i: i16 = 19;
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

#[derive(Hash, Eq, PartialEq, Clone, Copy)]
struct ExactKey {
    board: FastBoard,
    held: Option<u8>,
    qc: u8,
}

#[derive(Hash, Eq, PartialEq, Clone, Copy)]
struct BannedEdge {
    board: FastBoard,
    piece: u8,
    cell_key: u64,
}

struct ExactSearchCtx<'a> {
    fst: &'a FastShapeTable,
    pt: &'a ProdTable,
    q: &'a [u8],
    t_cpu_start: u64,
    aborted: bool,
    restart_layer: bool,
    ceiling_touched: bool,
    nodes_expanded: usize,
    geom_unreach_hits: usize,
    failed_max_z: HashMap<ExactKey, u8>,
    banned_edges: HashSet<BannedEdge>,
    witness_inputs: Vec<Vec<Input>>,
}

fn exact_dfs(
    ctx: &mut ExactSearchCtx,
    board: &FastBoard,
    held: Option<u8>,
    qc: usize,
    z_rem: u8,
    path: &mut Vec<(FastBoard, GeomMove)>,
) -> bool {
    if ctx.aborted || ctx.restart_layer {
        return false;
    }
    if (ctx.nodes_expanded & 1023) == 0 {
        if thread_cpu_us().saturating_sub(ctx.t_cpu_start) >= EXACT_CPU_LIMIT_US
            || ctx.failed_max_z.len() >= EXACT_MAX_TT_STATES
        {
            ctx.aborted = true;
            return false;
        }
    }
    let rem_g = board.garbage_rows as usize;
    if rem_g == 0 {
        let mut step_inputs = Vec::with_capacity(path.len());
        for &(ref step_b, ref gm) in path.iter() {
            if bfs_reach_official_180(ctx.fst, step_b, gm, false).is_none() {
                ctx.geom_unreach_hits += 1;
                ctx.banned_edges.insert(BannedEdge {
                    board: *step_b,
                    piece: gm.piece,
                    cell_key: gm.cell_key,
                });
                ctx.restart_layer = true;
                return false;
            }
            match bfs_reach_official_180(ctx.fst, step_b, gm, true) {
                Some(inps) => step_inputs.push(inps),
                None => {
                    // Requires 1-row gravity step not expressible via pure SD; abort layer so we
                    // never falsely emit PROVED_UNSAT_WINDOW.
                    ctx.aborted = true;
                    return false;
                }
            }
        }
        ctx.witness_inputs = step_inputs;
        return true;
    }

    let key = ExactKey { board: *board, held, qc: qc as u8 };
    if let Some(&prev_z) = ctx.failed_max_z.get(&key) {
        if prev_z >= z_rem {
            return false;
        }
    }

    let mut holes = [0u8; 9];
    for i in 0..rem_g {
        let row = rem_g - 1 - i;
        holes[i] = (!board.data[row] & 0x3FF).trailing_zeros() as u8;
    }
    let max_locks = rem_g + (z_rem as usize);
    let lb = lb_source_dp(ctx.pt, &holes[..rem_g], held, &ctx.q[qc..], max_locks);
    if (lb as usize) > max_locks {
        return false;
    }

    ctx.nodes_expanded += 1;
    let productive_only = z_rem == 0;
    let mut moves: Vec<GeomMove> = Vec::with_capacity(64);

    if let Some(h) = held {
        if qc < ctx.q.len() {
            let cur = ctx.q[qc];
            gen_geom_placements(ctx.fst, board, cur, false, productive_only, &mut ctx.ceiling_touched, &mut moves);
            if h != cur {
                gen_geom_placements(ctx.fst, board, h, true, productive_only, &mut ctx.ceiling_touched, &mut moves);
            }
        }
    } else {
        if qc < ctx.q.len() {
            gen_geom_placements(ctx.fst, board, ctx.q[qc], false, productive_only, &mut ctx.ceiling_touched, &mut moves);
        }
        if qc + 1 < ctx.q.len() {
            gen_geom_placements(ctx.fst, board, ctx.q[qc + 1], true, productive_only, &mut ctx.ceiling_touched, &mut moves);
        }
    }

    moves.sort_unstable_by_key(|m| (u8::from(m.ds == 0), m.norm_i));

    for gm in moves {
        if ctx.banned_edges.contains(&BannedEdge {
            board: *board,
            piece: gm.piece,
            cell_key: gm.cell_key,
        }) {
            continue;
        }
        let mut b2 = *board;
        let o = &ctx.fst.shapes[gm.piece as usize].orients[gm.orient_r as usize];
        let (_lines, ds, _) = b2.place_and_sift(o, gm.norm_i, gm.norm_j);
        if b2.rows >= 20 {
            ctx.ceiling_touched = true;
            continue;
        }
        let new_z = if ds > 0 {
            z_rem
        } else {
            if z_rem == 0 {
                continue;
            }
            z_rem - 1
        };
        let (new_held, next_qc) = if held.is_some() {
            if gm.did_hold {
                (Some(ctx.q[qc]), qc + 1)
            } else {
                (held, qc + 1)
            }
        } else if gm.did_hold {
            (Some(ctx.q[qc]), qc + 2)
        } else {
            (None, qc + 1)
        };

        path.push((*board, gm));
        if exact_dfs(ctx, &b2, new_held, next_qc, new_z, path) {
            return true;
        }
        path.pop();
        if ctx.aborted || ctx.restart_layer {
            return false;
        }
    }

    if !ctx.aborted && !ctx.restart_layer && !ctx.ceiling_touched {
        let entry = ctx.failed_max_z.entry(key).or_insert(0);
        if z_rem >= *entry {
            *entry = z_rem;
        }
    }
    false
}

struct ExactOutcome {
    status: &'static str,
    lb_src: u8,
    lb_cert: u8,
    u_exact: u8,
    ceiling_hit: bool,
    geom_unreach: usize,
    cpu_ms: f64,
    witness_inputs: Vec<Vec<Input>>,
}

fn solve_exact_window(
    fst: &FastShapeTable,
    pt: &ProdTable,
    board: &FastBoard,
    hold: Option<u8>,
    q: &[u8],
    k_window: usize,
) -> ExactOutcome {
    let t0 = thread_cpu_us();
    let g = board.garbage_rows as usize;
    let mut holes = [0u8; 9];
    for i in 0..g {
        let row = g - 1 - i;
        holes[i] = (!board.data[row] & 0x3FF).trailing_zeros() as u8;
    }
    let lb_src = lb_source_dp(pt, &holes[..g], hold, q, k_window);
    let mut lb_cert = if lb_src == u8::MAX {
        (k_window + 1) as u8
    } else {
        lb_src.max(g as u8)
    };
    let mut status = if lb_cert > k_window as u8 {
        "PROVED_UNSAT_WINDOW"
    } else {
        "UNKNOWN_LIMIT"
    };
    let mut u_exact = 99u8;
    let mut any_ceiling = false;
    let mut tot_unreach = 0usize;
    let mut witness_inputs = Vec::new();

    if status != "PROVED_UNSAT_WINDOW" {
        let mut shared_banned: HashSet<BannedEdge> = HashSet::new();
        for b in (lb_cert as usize)..=k_window {
            let z_budget = (b - g) as u8;
            let mut ctx = ExactSearchCtx {
                fst,
                pt,
                q,
                t_cpu_start: t0,
                aborted: false,
                restart_layer: false,
                ceiling_touched: false,
                nodes_expanded: 0,
                geom_unreach_hits: 0,
                failed_max_z: HashMap::new(),
                banned_edges: shared_banned.clone(),
                witness_inputs: Vec::new(),
            };
            let mut path = Vec::with_capacity(b);
            let mut found;
            loop {
                ctx.restart_layer = false;
                ctx.failed_max_z.clear();
                path.clear();
                found = exact_dfs(&mut ctx, board, hold, 0, z_budget, &mut path);
                if !ctx.restart_layer || ctx.aborted || found {
                    break;
                }
            }
            shared_banned = ctx.banned_edges;
            tot_unreach += ctx.geom_unreach_hits;
            if ctx.ceiling_touched {
                any_ceiling = true;
            }
            if found {
                u_exact = b as u8;
                witness_inputs = ctx.witness_inputs;
                status = if any_ceiling {
                    "FOUND_SUBCEILING"
                } else {
                    "CERT_OPTIMAL_FOUND"
                };
                break;
            } else if ctx.aborted {
                status = "UNKNOWN_LIMIT";
                break;
            } else if ctx.ceiling_touched {
                status = "UNKNOWN_CEILING_BOUNDARY";
                break;
            } else {
                lb_cert = (b + 1) as u8;
                if lb_cert > k_window as u8 {
                    status = "PROVED_UNSAT_WINDOW";
                    break;
                }
            }
        }
    }
    let cpu_ms = (thread_cpu_us().saturating_sub(t0) as f64) / 1000.0;
    ExactOutcome {
        status,
        lb_src,
        lb_cert,
        u_exact,
        ceiling_hit: any_ceiling,
        geom_unreach: tot_unreach,
        cpu_ms,
        witness_inputs,
    }
}

fn verify_inputs_on_stacker(st0: &Stacker, target_g: usize, steps: &[Vec<Input>]) -> bool {
    let mut st = st0.clone();
    let mut ds_tot = 0usize;
    for mv in steps {
        if mv.is_empty() {
            return false;
        }
        let mut m = mv.clone();
        if m.pop() != Some(Input::HD) {
            return false;
        }
        st.run(m);
        let (_, ds) = st.hard_drop();
        if st.is_top_out() {
            return false;
        }
        ds_tot += ds;
        if ds_tot >= target_g {
            return true;
        }
        if st.current_piece_type().is_none() {
            return false;
        }
    }
    !st.is_top_out() && ds_tot >= target_g
}

fn build_formal_cfg(sm: Arc<SpatialValueModel>) -> BeamConfig {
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
    cfg
}

fn run_seed_paired(
    seed: u64,
    fst: &FastShapeTable,
    pt: &ProdTable,
    ai: &mut FastAI,
) -> (String, Vec<String>, Vec<String>) {
    let t_wall = Instant::now();
    let mut st = Stacker::new(Ruleset::jstris_180().into(), BSConfig::jstris_100l(Some(seed)));
    let mut tracker = BagTracker::new();
    let mut ds_tot = 0usize;
    let mut pcs = 0usize;
    let mut mid_cpu_ms = 0.0f64;

    // Trajectory trace for separate offline Safe Early-Stop analysis: (pcs_used, rem_g, lb_cert_safe, cum_cpu_ms)
    let mut trace_mid: Vec<(usize, usize, usize, f64)> = Vec::with_capacity(220);

    // 1. Run shared formal midgame until first entry into `rem_g == g_vis && rem_g <= 6`
    while ds_tot < 100 && !st.is_top_out() && st.current_piece_type().is_some() && pcs < 320 {
        let rem_g = 100 - ds_tot;
        let g_vis = st.garbage_rows();
        if rem_g == g_vis && rem_g <= 6 {
            break;
        }
        trace_mid.push((pcs, rem_g, rem_g, mid_cpu_ms));
        let snap = st.snapshot().unwrap();
        assert_eq!(snap.queue.len(), 6, "strict legal Next-5 violation");
        let bm = tracker.observe(snap.hold, &snap.queue);
        let ctx = GameContext {
            garbage_rows: Some(g_vis as u16),
            remaining_garbage: Some(rem_g as u16),
            next_bag_mask: Some(bm),
        };
        let t0 = thread_cpu_us();
        let mut mv = match ai.search_with_ctx(&snap, ctx) {
            Some(r) => r.inputs,
            None => break,
        };
        mid_cpu_ms += (thread_cpu_us().saturating_sub(t0) as f64) / 1000.0;
        assert_eq!(mv.pop(), Some(Input::HD));
        st.run(mv);
        let (_, ds) = st.hard_drop();
        pcs += 1;
        ds_tot += ds;
    }

    let entry_g = 100usize.saturating_sub(ds_tot);
    let entry_fb = st.snapshot().map(|s| FastBoard::from_basic_matrix(&s.matrix, st.garbage_rows() as u16));
    let entry_cap_h = entry_fb.map_or(0, |b| b.rows.saturating_sub(b.garbage_rows));

    // === ARM A: A0_Formal from exact entry ===
    let mut st_a0 = st.clone();
    let mut tr_a0 = tracker.clone();
    let mut ds_a0 = ds_tot;
    let mut pcs_a0 = pcs;
    let mut a0_end_cpu_ms = 0.0f64;
    while ds_a0 < 100 && !st_a0.is_top_out() && st_a0.current_piece_type().is_some() && pcs_a0 < 320 {
        let rem_g = 100 - ds_a0;
        let g_vis = st_a0.garbage_rows();
        let snap = st_a0.snapshot().unwrap();
        assert_eq!(snap.queue.len(), 6, "strict legal Next-5 violation");
        let bm = tr_a0.observe(snap.hold, &snap.queue);
        let ctx = GameContext {
            garbage_rows: Some(g_vis as u16),
            remaining_garbage: Some(rem_g as u16),
            next_bag_mask: Some(bm),
        };
        let t0 = thread_cpu_us();
        let mut mv = match ai.search_with_ctx(&snap, ctx) {
            Some(r) => r.inputs,
            None => break,
        };
        a0_end_cpu_ms += (thread_cpu_us().saturating_sub(t0) as f64) / 1000.0;
        assert_eq!(mv.pop(), Some(Input::HD));
        st_a0.run(mv);
        let (_, ds) = st_a0.hard_drop();
        pcs_a0 += 1;
        ds_a0 += ds;
    }
    let a0_ok = u8::from(ds_a0 == 100 && !st_a0.is_top_out());
    let a0_end_pcs = pcs_a0 - pcs;

    // === ARM B: E7_ExactEndgame (Exact Challenger ONLY — NO early termination!) ===
    let mut st_e7 = st.clone();
    let mut tr_e7 = tracker.clone();
    let mut ds_e7 = ds_tot;
    let mut pcs_e7 = pcs;
    let mut e7_exact_cpu_ms = 0.0f64;
    let mut e7_fallback_cpu_ms = 0.0f64;
    let mut e7_hit_g = 0usize;
    let mut e7_exact_calls = 0usize;
    let mut e7_unsat_calls = 0usize;
    let mut e7_unk_calls = 0usize;
    let mut step_rows: Vec<String> = Vec::new();
    let mut trace_e7 = trace_mid;

    while ds_e7 < 100 && !st_e7.is_top_out() && st_e7.current_piece_type().is_some() && pcs_e7 < 320 {
        let rem_g = 100 - ds_e7;
        let g_vis = st_e7.garbage_rows();
        let snap = st_e7.snapshot().unwrap();
        assert_eq!(snap.queue.len(), 6, "strict legal Next-5 violation");
        let bm = tr_e7.observe(snap.hold, &snap.queue);

        let mut committed = false;
        if rem_g == g_vis && rem_g >= 1 && rem_g <= 6 {
            e7_exact_calls += 1;
            let fb = FastBoard::from_basic_matrix(&snap.matrix, g_vis as u16);
            let cap_h = fb.rows.saturating_sub(fb.garbage_rows);
            let hold_u8 = snap.hold.map(|c| color_to_idx(c) as u8);
            let mut q: Vec<u8> = snap.queue.iter().map(|&c| color_to_idx(c) as u8).collect();
            let mut k_win = if hold_u8.is_some() { q.len() } else { q.len().saturating_sub(1) };
            if bm.count_ones() == 1 {
                q.push(bm.trailing_zeros() as u8);
                k_win += 1;
            }
            let out = solve_exact_window(fst, pt, &fb, hold_u8, &q, k_win);
            e7_exact_cpu_ms += out.cpu_ms;

            let safe_lb = if !out.ceiling_hit { (out.lb_cert as usize).max(rem_g) } else { rem_g };
            trace_e7.push((pcs_e7, rem_g, safe_lb, mid_cpu_ms + e7_exact_cpu_ms + e7_fallback_cpu_ms));

            step_rows.push(format!(
                "STEP,{},{},{},{},{},{},{},{},{},{},{:.2},{}",
                seed, rem_g, cap_h, u8::from(hold_u8.is_some()), k_win,
                out.lb_src, out.lb_cert, out.u_exact, out.status,
                u8::from(out.ceiling_hit), out.cpu_ms, out.geom_unreach
            ));

            if out.status == "CERT_OPTIMAL_FOUND"
                && verify_inputs_on_stacker(&st_e7, rem_g, &out.witness_inputs)
            {
                e7_hit_g = rem_g;
                for mv in out.witness_inputs {
                    let mut m = mv;
                    assert_eq!(m.pop(), Some(Input::HD));
                    st_e7.run(m);
                    let (_, ds) = st_e7.hard_drop();
                    pcs_e7 += 1;
                    ds_e7 += ds;
                    if st_e7.is_top_out() || ds_e7 >= 100 {
                        break;
                    }
                }
                committed = true;
            } else if out.status == "PROVED_UNSAT_WINDOW" {
                e7_unsat_calls += 1;
            } else {
                e7_unk_calls += 1;
            }
        }

        if committed {
            break;
        }
        // Fallback to A0_Formal for 1 move
        let ctx = GameContext {
            garbage_rows: Some(g_vis as u16),
            remaining_garbage: Some(rem_g as u16),
            next_bag_mask: Some(bm),
        };
        let t0 = thread_cpu_us();
        let mut mv = match ai.search_with_ctx(&snap, ctx) {
            Some(r) => r.inputs,
            None => break,
        };
        e7_fallback_cpu_ms += (thread_cpu_us().saturating_sub(t0) as f64) / 1000.0;
        assert_eq!(mv.pop(), Some(Input::HD));
        st_e7.run(mv);
        let (_, ds) = st_e7.hard_drop();
        pcs_e7 += 1;
        ds_e7 += ds;
    }

    let e7_ok = u8::from(ds_e7 == 100 && !st_e7.is_top_out());
    let e7_end_pcs = pcs_e7 - pcs;
    let e7_end_cpu_ms = e7_exact_cpu_ms + e7_fallback_cpu_ms;
    let full_e7_cpu_ms = mid_cpu_ms + e7_end_cpu_ms;

    // === SEPARATE OFFLINE SAFE EARLY-STOP ANALYSIS (0% interference with Arm B!) ===
    let mut stop_rows: Vec<String> = Vec::new();
    for &b_target in &[161usize, 170, 175, 180, 185] {
        let mut aborted = false;
        let mut ab_pcs = pcs_e7;
        let mut ab_rem_g = 0usize;
        let mut ab_cpu_ms = full_e7_cpu_ms;
        for &(p_used, r_g, lb_c, c_ms) in &trace_e7 {
            if p_used + lb_c > b_target {
                aborted = true;
                ab_pcs = p_used;
                ab_rem_g = r_g;
                ab_cpu_ms = c_ms;
                break;
            }
        }
        let false_neg = u8::from(aborted && e7_ok == 1 && pcs_e7 <= b_target);
        let saved_pct = if full_e7_cpu_ms > 0.0 {
            100.0 * (full_e7_cpu_ms - ab_cpu_ms) / full_e7_cpu_ms
        } else {
            0.0
        };
        stop_rows.push(format!(
            "STOP,{},{},{},{},{},{},{:.1},{:.1},{:.2},{}",
            seed, b_target, pcs_e7, u8::from(aborted), ab_pcs, ab_rem_g,
            ab_cpu_ms, full_e7_cpu_ms, saved_pct, false_neg
        ));
    }

    let game_row = format!(
        "GAME,{},{},{},{},{},{},{},{},{},{},{},{},{},{},{:.1},{:.1},{:.1},{:.1},{:.1},{:.1}",
        seed, pcs, entry_g, entry_cap_h,
        a0_ok, pcs_a0, a0_end_pcs,
        e7_ok, pcs_e7, e7_end_pcs, (pcs_e7 as i64) - (pcs_a0 as i64),
        e7_hit_g, e7_exact_calls, e7_unsat_calls + e7_unk_calls,
        mid_cpu_ms, a0_end_cpu_ms, e7_exact_cpu_ms, e7_fallback_cpu_ms, e7_end_cpu_ms,
        t_wall.elapsed().as_secs_f64()
    );
    (game_row, step_rows, stop_rows)
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let start_idx: usize = args.get(1).and_then(|s| s.parse().ok()).unwrap_or(0);
    let count: usize = args.get(2).and_then(|s| s.parse().ok()).unwrap_or(NUM_SEEDS);
    let threads: usize = args.get(3).and_then(|s| s.parse().ok()).unwrap_or(4);

    let fst = FastShapeTable::jstris_180();
    let pt = ProdTable::from_fst(&fst);

    let mut sm = SpatialValueModel::load_from_file(BC4_PATH).expect("load BC-4");
    sm.prepare_fast();
    let sm_arc = Arc::new(sm);

    let seeds: Vec<u64> = (start_idx..(start_idx + count).min(NUM_SEEDS))
        .map(|i| SEED_BASE + i as u64)
        .collect();

    let out_games: Arc<Mutex<Vec<String>>> = Arc::new(Mutex::new(Vec::new()));
    let out_steps: Arc<Mutex<Vec<String>>> = Arc::new(Mutex::new(Vec::new()));
    let out_stops: Arc<Mutex<Vec<String>>> = Arc::new(Mutex::new(Vec::new()));
    let next_i = std::sync::atomic::AtomicUsize::new(0);

    std::thread::scope(|s| {
        for _ in 0..threads.max(1).min(seeds.len().max(1)) {
            let sm_ref = Arc::clone(&sm_arc);
            let fst_ref = &fst;
            let pt_ref = &pt;
            let seeds_ref = seeds.as_slice();
            let og = Arc::clone(&out_games);
            let os = Arc::clone(&out_steps);
            let ot = Arc::clone(&out_stops);
            let ni = &next_i;
            s.spawn(move || {
                let mut ai = FastAI::new(build_formal_cfg(Arc::clone(&sm_ref)));
                loop {
                    let idx = ni.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
                    if idx >= seeds_ref.len() {
                        break;
                    }
                    let (g_row, st_rows, sp_rows) = run_seed_paired(seeds_ref[idx], fst_ref, pt_ref, &mut ai);
                    og.lock().unwrap().push(g_row);
                    os.lock().unwrap().extend(st_rows);
                    ot.lock().unwrap().extend(sp_rows);
                }
            });
        }
    });

    println!("GAME_HDR,seed,mid_pcs,entry_g,entry_cap_h,a0_ok,a0_tot_pcs,a0_end_pcs,e7_ok,e7_tot_pcs,e7_end_pcs,delta_pcs,e7_hit_g,e7_calls,e7_fallbacks,mid_cpu_ms,a0_end_cpu_ms,e7_exact_cpu_ms,e7_fb_cpu_ms,e7_end_cpu_ms,wall_s");
    let mut g_rows = out_games.lock().unwrap();
    g_rows.sort();
    for r in g_rows.iter() {
        println!("{}", r);
    }
    println!("STEP_HDR,seed,rem_g,cap_h,has_hold,k_win,lb_src,lb_cert,u_exact,status,ceiling_hit,exact_cpu_ms,geom_unreach");
    for r in out_steps.lock().unwrap().iter() {
        println!("{}", r);
    }
    println!("STOP_HDR,seed,b_target,e7_tot_pcs,aborted,ab_pcs,ab_rem_g,ab_cpu_ms,full_cpu_ms,saved_pct,false_neg");
    for r in out_stops.lock().unwrap().iter() {
        println!("{}", r);
    }
}
