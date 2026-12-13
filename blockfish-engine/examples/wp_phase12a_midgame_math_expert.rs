//! Phase 12A: Continuous-Refill Midgame Mathematical Local Expert (`MathMidgameExpert`)
//! vs Frozen `BC-4` (`M0_ContLocal_NoR`) — Discovery, Multi-Exit Enumeration & Common Legal Competition.
//!
//! Fresh locked unseen seeds: `670001..=670016` (16 seeds × 4 midgame depths `ds ∈ {15,35,55,75}` = 64 states).
//!
//! Key design:
//! - Ports ALL Phase 10 exact mathematical components to continuous-refill midgame:
//!   1. `LB_src` (Source-Hold-Hole DP on top `d` known visible garbage holes),
//!   2. `z`-layered Productive / Prep Search (`d ∈ {1, 2, 3}`, `z ∈ {0, 1, 2}`, `b = d + z <= K = 6/7`),
//!   3. Official Jstris §2.1 continuous-refill tracking (`u_spawned` unknown bottom rows pushed on `lines == 0`
//!      or `g_vis < 3`, strictly preserving top-`d` known hole geometry below ceiling `y + u_spawned < 20`),
//!   4. Complete Geometric Superset + §2.4 Ceiling Guard,
//!   5. Complete State Deduplication (`MidKey`),
//!   6. Official Jstris 180° Physical BFS Certification (pre-verified root moves + path verification).
//! - Multi-exit enumeration (NOT single greedy shortest path!): enumerates diverse physically certified
//!   exits within `60 ms` CPU cap, scores each exit with a common continuous-refill exit value
//!   (`b*100 + mean_4CRN(SpatialValueModel(exit, r_eff=53-d))`), and selects the best root move `m_math`.
//! - On every disagreement (`m_math != m_bc4`), evaluates BOTH `m_bc4` and `m_math` under a
//!   COMMON, STRICTLY LEGAL, continuous-refill 9L continuation evaluator (`8` CRN worlds + true seed).

use std::collections::{HashMap, HashSet, VecDeque};
use std::sync::{Arc, Mutex};
use std::time::Instant;

use block_stacker::{Config as BSConfig, Ruleset, Stacker};
use blockfish::ai::beam::{BeamConfig, GameContext};
use blockfish::ai::fast::{color_to_idx, idx_to_color, FastBoard, FastOrient, FastShapeTable};
use blockfish::ai::spatial_val::SpatialValueModel;
use blockfish::ai::{FastAI, Snapshot};
use blockfish::{BasicMatrix, Color, Input, StackerExt};

const BC4_PATH: &str = "models/spatial_bc4.txt";
const SEED_BASE: u64 = 670001;
const NUM_SEEDS: usize = 16;
const TARGET_DS: [usize; 4] = [15, 35, 55, 75];
const MATH_CPU_LIMIT_US: u64 = 60_000; // 60 ms strict midgame budget per move
const MATH_MAX_STATES: usize = 60_000;
const CRN_EVAL_WORLDS: usize = 8;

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

fn char_to_idx(ch: char) -> usize {
    match ch {
        'I' => 0,
        'O' => 1,
        'T' => 2,
        'S' => 3,
        'Z' => 4,
        'L' => 5,
        _ => 6,
    }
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

/// §8.2 Productive Direct-Clear Table verified from `FastShapeTable::jstris_180()`.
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

/// §9.2 Admissible Source-Hold-Hole DP lower bound `LB_src` for clearing `d` top holes.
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

#[derive(Clone, Copy, PartialEq, Eq, Hash)]
struct RootMoveKey {
    piece: u8,
    did_hold: bool,
    cell_key: u64,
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
    // Shift spawn height relative to known board coordinates by `-u_spawned`
    // because `u_spawned` unknown bottom rows have pushed the stack up by `u_spawned`.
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

/// Evaluate a midgame exit state `(exit_b, exit_hold, exit_qc, cleared_d, b_pcs, u_spawned)`
/// using frozen `BC-4`'s continuous-refill `SpatialValueModel` averaged over 4 CRN refill worlds.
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
    crn_seed: u64,
) -> i64 {
    let r_eff = 53u16.saturating_sub(cleared_d as u16).max(20);
    // Match `beam.rs` `avail_mask_from_q`: known remaining pieces in queue + bag_mask if < 5 remaining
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
    let target_g = (exit_b.garbage_rows as usize) + (u_spawned as usize);
    let mut sum = 0i64;
    for w in 0..4u64 {
        let mut b_sim = *exit_b;
        let mut rng = crn_seed
            .wrapping_add(w.wrapping_mul(0x9E37_79B9_7F4A_7C15))
            .wrapping_mul(6364136223846793005)
            .wrapping_add(1442695040888963407);
        b_sim.spawn_cheese_to(r_eff, target_g, &mut rng);
        sum += sm.evaluate_board_with_bag(&b_sim, r_eff, exit_hold, avail_mask);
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

struct RootBest {
    score: i64,
    cleared_d: u8,
    b_pcs: u8,
    inputs: Vec<Input>,
    exits_found: usize,
}

struct MathMidCtx<'a> {
    fst: &'a FastShapeTable,
    pt: &'a ProdTable,
    sm: &'a SpatialValueModel,
    q: &'a [u8],
    bag_mask: u8,
    crn_seed: u64,
    t0: u64,
    aborted: bool,
    nodes: usize,
    exits_eval: usize,
    geom_unreach: usize,
    visited: HashMap<(MidKey, u8, u8), i64>, // (state, target_d_rem, z_rem) -> seen
    root_bests: HashMap<RootMoveKey, RootBest>,
}

fn mid_enum_dfs(
    ctx: &mut MathMidCtx,
    board: &FastBoard,
    held: Option<u8>,
    qc: usize,
    d_rem: u8,
    z_rem: u8,
    cleared_d: u8,
    b_pcs: u8,
    u_spawned: u8,
    root_key: RootMoveKey,
    root_inputs: &[Input],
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
        // Physically verify all remaining steps `1..path.len()` (root step 0 was already verified!)
        for &(ref sb, su, ref gm) in path.iter().skip(1) {
            if bfs_reach_official_180(ctx.fst, sb, gm, su, false).is_none() {
                ctx.geom_unreach += 1;
                return;
            }
        }
        let sc = score_midgame_exit(
            ctx.sm, board, held, ctx.q, qc, ctx.bag_mask, cleared_d, b_pcs, u_spawned, ctx.crn_seed,
        );
        ctx.exits_eval += 1;
        let entry = ctx.root_bests.entry(root_key).or_insert_with(|| RootBest {
            score: i64::MAX,
            cleared_d,
            b_pcs,
            inputs: root_inputs.to_vec(),
            exits_found: 0,
        });
        entry.exits_found += 1;
        if sc < entry.score {
            entry.score = sc;
            entry.cleared_d = cleared_d;
            entry.b_pcs = b_pcs;
        }
        return;
    }

    let rem_g = board.garbage_rows as usize;
    if rem_g < d_rem as usize {
        return;
    }

    // Admissible `LB_src` pruning on top `d_rem` known visible holes!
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
    // Deduplicate identical `(board, held, qc, u_spawned, d_rem, z_rem)` under same root move
    if let Some(&prev_root_ck) = ctx.visited.get(&(mk, d_rem, z_rem)) {
        if prev_root_ck == (root_key.cell_key as i64) {
            return;
        }
    }
    ctx.visited.insert((mk, d_rem, z_rem), root_key.cell_key as i64);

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
    } else {
        if qc < ctx.q.len() {
            gen_geom_placements(ctx.fst, board, ctx.q[qc], false, productive_only, u_spawned, &mut moves);
        }
        if qc + 1 < ctx.q.len() {
            gen_geom_placements(ctx.fst, board, ctx.q[qc + 1], true, productive_only, u_spawned, &mut moves);
        }
    }

    // Prioritize productive moves & lower placements first so best exits are found immediately
    moves.sort_unstable_by_key(|m| (u8::from(m.ds == 0), m.norm_i));

    for gm in moves {
        let mut b2 = *board;
        let o = &ctx.fst.shapes[gm.piece as usize].orients[gm.orient_r as usize];
        let (lines, ds, _) = b2.place_and_sift(o, gm.norm_i, gm.norm_j);
        // Official Jstris §2.1 continuous-refill tracking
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

        path.push((*board, u_spawned, gm));
        mid_enum_dfs(
            ctx, &b2, new_held, next_qc, new_d_rem, new_z,
            cleared_d + (ds as u8), b_pcs + 1, new_u,
            root_key, root_inputs, path,
        );
        path.pop();
        if ctx.aborted {
            return;
        }
    }
}

struct MathMidResult {
    best_root: Option<(RootMoveKey, Vec<Input>, i64, u8, u8)>,
    n_roots: usize,
    n_exits: usize,
    nodes: usize,
    geom_unreach: usize,
    cpu_ms: f64,
}

fn run_math_midgame_expert(
    fst: &FastShapeTable,
    pt: &ProdTable,
    sm: &SpatialValueModel,
    board: &FastBoard,
    hold: Option<u8>,
    q: &[u8],
    bag_mask: u8,
    k_win: usize,
    crn_seed: u64,
) -> MathMidResult {
    let t0 = thread_cpu_us();
    let mut ctx = MathMidCtx {
        fst,
        pt,
        sm,
        q: &q[..q.len().min(k_win + 1)],
        bag_mask,
        crn_seed,
        t0,
        aborted: false,
        nodes: 0,
        exits_eval: 0,
        geom_unreach: 0,
        visited: HashMap::new(),
        root_bests: HashMap::new(),
    };

    // Generate & physically certify ALL legal root moves ONCE
    let mut root_moves: Vec<GeomMove> = Vec::with_capacity(64);
    if let Some(h) = hold {
        if !ctx.q.is_empty() {
            let cur = ctx.q[0];
            gen_geom_placements(fst, board, cur, false, false, 0, &mut root_moves);
            if h != cur {
                gen_geom_placements(fst, board, h, true, false, 0, &mut root_moves);
            }
        }
    } else {
        if !ctx.q.is_empty() {
            gen_geom_placements(fst, board, ctx.q[0], false, false, 0, &mut root_moves);
        }
        if ctx.q.len() > 1 {
            gen_geom_placements(fst, board, ctx.q[1], true, false, 0, &mut root_moves);
        }
    }

    let mut legal_roots: Vec<(GeomMove, Vec<Input>)> = Vec::with_capacity(root_moves.len());
    for gm in root_moves {
        if let Some(inps) = bfs_reach_official_180(fst, board, &gm, 0, true) {
            legal_roots.push((gm, inps));
        }
    }
    legal_roots.sort_unstable_by_key(|(m, _)| (u8::from(m.ds == 0), m.norm_i));

    // Multi-scale layered enumeration: prioritize low-z deep downstacks first:
    // (d=3,z=0), (d=2,z=0), (d=3,z=1), (d=2,z=1), (d=1,z=0), (d=3,z=2), (d=2,z=2), (d=1,z=1)
    let specs: [(u8, u8); 8] = [
        (3, 0), (2, 0), (3, 1), (2, 1), (1, 0), (3, 2), (2, 2), (1, 1),
    ];

    let g_vis = board.garbage_rows;
    let mut path = Vec::with_capacity(8);
    for &(d_tgt, z_tgt) in &specs {
        if ctx.aborted {
            break;
        }
        if d_tgt > g_vis || (d_tgt as usize) + (z_tgt as usize) > k_win {
            continue;
        }
        for (gm, inps) in &legal_roots {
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
            let (new_held, next_qc) = if hold.is_some() {
                if gm.did_hold { (Some(ctx.q[0]), 1) } else { (hold, 1) }
            } else if gm.did_hold {
                (Some(ctx.q[0]), 2)
            } else {
                (None, 1)
            };
            let rk = RootMoveKey { piece: gm.piece, did_hold: gm.did_hold, cell_key: gm.cell_key };
            path.clear();
            path.push((*board, 0, *gm));
            mid_enum_dfs(
                &mut ctx, &b2, new_held, next_qc, new_d_rem, new_z,
                ds as u8, 1, add_u, rk, inps, &mut path,
            );
        }
    }

    let cpu_ms = (thread_cpu_us().saturating_sub(t0) as f64) / 1000.0;
    let best_root = ctx
        .root_bests
        .iter()
        .min_by_key(|(_, v)| v.score)
        .map(|(&k, v)| (k, v.inputs.clone(), v.score, v.cleared_d, v.b_pcs));

    MathMidResult {
        best_root,
        n_roots: ctx.root_bests.len(),
        n_exits: ctx.exits_eval,
        nodes: ctx.nodes,
        geom_unreach: ctx.geom_unreach,
        cpu_ms,
    }
}

fn build_cfg(sm: Arc<SpatialValueModel>, formal: bool) -> BeamConfig {
    let mut cfg = BeamConfig::default();
    cfg.beam_width = if formal { 80 } else { 24 };
    cfg.max_per_root = if formal { 16 } else { 8 };
    cfg.rollout_top_k = 0;
    cfg.rollout_horizon = 0;
    cfg.rollout_samples = 0;
    cfg.rerank_roots = 0;
    cfg.pimc_worlds = 0;
    cfg.pimc_horizon = 0;
    cfg.root_pimc_prescreen_worlds = 0;
    cfg.root_pimc_worlds = if formal { 16 } else { 0 };
    cfg.root_pimc_horizon = if formal { 10 } else { 0 };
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

fn fast_board_to_snapshot(b: &FastBoard, hold: Option<u8>, q6: &[u8]) -> Snapshot {
    let mut mat = BasicMatrix::with_cols(10);
    for r in 0..(b.rows as usize) {
        for c in 0..10 {
            if (b.data[r] & (1u16 << c)) != 0 {
                mat.set((r as u16, c as u16));
            }
        }
    }
    Snapshot {
        matrix: mat,
        hold: hold.map(|idx| idx_to_color(idx as usize)),
        queue: q6.iter().map(|&idx| idx_to_color(idx as usize)).collect(),
    }
}

fn draw_from_bag(bag: &mut u8, rng: &mut u64) -> u8 {
    if *bag == 0 {
        *bag = 0x7F;
    }
    let cnt = bag.count_ones();
    *rng = rng.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
    let pick = ((*rng >> 33) as u32) % cnt;
    let mut rem = pick;
    for p in 0..7u8 {
        if (*bag & (1u8 << p)) != 0 {
            if rem == 0 {
                *bag &= !(1u8 << p);
                if *bag == 0 {
                    *bag = 0x7F;
                }
                return p;
            }
            rem -= 1;
        }
    }
    0
}

/// Strictly LEGAL Common CRN 9L Continuous-Refill Continuation Evaluator.
/// Given the board AFTER root move 1 `(b1, hold1, q_known_after, bag_after, ds1)` and a world seed `w_seed`,
/// generates an identical future piece sequence & Jstris hole stream for both competitors and rolls out
/// `9 - ds1` additional garbage clears under Official Jstris §2.1 continuous refill using common `ai_fast`.
fn eval_crn_9l_world(
    fst: &FastShapeTable,
    ai_fast: &mut FastAI,
    b0: &FastBoard,
    hold0: Option<u8>,
    q0: &[u8],
    bag0: u8,
    first_mv_piece: u8,
    first_mv_orient: u8,
    first_mv_i: i16,
    first_mv_j: i16,
    first_did_hold: bool,
    w_seed: u64,
) -> usize {
    let mut rng = w_seed.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
    let mut b = *b0;
    let o = &fst.shapes[first_mv_piece as usize].orients[first_mv_orient as usize];
    let (lines, ds, _) = b.place_and_sift(o, first_mv_i, first_mv_j);
    let mut ds_tot = ds;
    let mut pcs = 1usize;

    // Apply Official Jstris §2.1 refill after move 1
    let mut rem_g = 53u16.saturating_sub(ds as u16);
    if lines == 0 {
        b.spawn_cheese_to(rem_g, 9, &mut rng);
    } else if ds > 0 && b.garbage_rows < 3 {
        b.spawn_cheese_to(rem_g, (b.garbage_rows as usize) + 1, &mut rng);
    }

    // Build shared legal future queue starting from known `q0`
    let mut bag = bag0;
    let mut q_full: Vec<u8> = q0.to_vec();
    while q_full.len() < 48 {
        q_full.push(draw_from_bag(&mut bag, &mut rng));
    }
    let (mut hold, mut qc) = if hold0.is_some() {
        if first_did_hold { (Some(q_full[0]), 1usize) } else { (hold0, 1usize) }
    } else if first_did_hold {
        (Some(q_full[0]), 2usize)
    } else {
        (None, 1usize)
    };
    let mut live_bm = bag0;

    while ds_tot < 9 && pcs < 40 && b.rows < 20 {
        let q6 = &q_full[qc..qc + 6];
        let snap = fast_board_to_snapshot(&b, hold, q6);
        let ctx = GameContext {
            garbage_rows: Some(b.garbage_rows as u16),
            remaining_garbage: Some(53),
            next_bag_mask: Some(live_bm),
        };
        let res = match ai_fast.search_with_ctx(&snap, ctx) {
            Some(r) => r,
            None => return 40,
        };
        let fp = res.best_place;
        let fo = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
        let (l, d, _) = b.place_and_sift(fo, fp.norm_i, fp.norm_j);
        ds_tot += d;
        pcs += 1;
        rem_g = rem_g.saturating_sub(d as u16);
        if l == 0 {
            b.spawn_cheese_to(rem_g, 9, &mut rng);
        } else if d > 0 && b.garbage_rows < 3 {
            b.spawn_cheese_to(rem_g, (b.garbage_rows as usize) + 1, &mut rng);
        }
        let step_adv = if hold.is_none() && fp.did_hold { 2 } else { 1 };
        if fp.did_hold {
            hold = Some(q_full[qc]);
        }
        for s in 0..step_adv {
            let rev = qc + 6 + s;
            if rev < q_full.len() {
                let bit = 1u8 << q_full[rev];
                if (live_bm & bit) != 0 {
                    live_bm &= !bit;
                    if live_bm == 0 { live_bm = 0x7F; }
                } else {
                    live_bm = 0x7F & !bit;
                }
            }
        }
        qc += step_adv;
    }
    pcs
}

fn eval_real_9l(st0: &Stacker, tr0: &BagTracker, ai_fast: &mut FastAI, first_inputs: &[Input]) -> usize {
    let mut st = st0.clone();
    let mut tr = tr0.clone();
    let mut m0 = first_inputs.to_vec();
    if m0.pop() != Some(Input::HD) {
        return 40;
    }
    st.run(m0);
    let (_, ds0) = st.hard_drop();
    if st.is_top_out() {
        return 40;
    }
    let mut ds_tot = ds0;
    let mut pcs = 1usize;
    while ds_tot < 9 && pcs < 40 && !st.is_top_out() && st.current_piece_type().is_some() {
        let snap = st.snapshot().unwrap();
        let bm = tr.observe(snap.hold, &snap.queue);
        let ctx = GameContext {
            garbage_rows: Some(st.garbage_rows() as u16),
            remaining_garbage: Some(53),
            next_bag_mask: Some(bm),
        };
        let mut mv = match ai_fast.search_with_ctx(&snap, ctx) {
            Some(r) => r.inputs,
            None => return 40,
        };
        assert_eq!(mv.pop(), Some(Input::HD));
        st.run(mv);
        let (_, d) = st.hard_drop();
        ds_tot += d;
        pcs += 1;
    }
    if st.is_top_out() { 40 } else { pcs }
}

fn process_seed(
    seed: u64,
    fst: &FastShapeTable,
    pt: &ProdTable,
    sm: &SpatialValueModel,
    ai_formal: &mut FastAI,
    ai_fast: &mut FastAI,
) -> Vec<String> {
    let mut rows = Vec::new();
    let mut st = Stacker::new(Ruleset::jstris_180().into(), BSConfig::jstris_100l(Some(seed)));
    let mut tr = BagTracker::new();
    let mut ds_tot = 0usize;
    let mut pcs = 0usize;
    let mut next_tgt_idx = 0usize;

    while next_tgt_idx < TARGET_DS.len() && ds_tot < 92 && !st.is_top_out() && st.current_piece_type().is_some() && pcs < 260 {
        let snap = st.snapshot().unwrap();
        assert_eq!(snap.queue.len(), 6);
        let bm = tr.observe(snap.hold, &snap.queue);
        let g_vis = st.garbage_rows();

        if ds_tot >= TARGET_DS[next_tgt_idx] && g_vis >= 3 && snap.hold.is_some() {
            let t_wall = Instant::now();
            let fb = FastBoard::from_basic_matrix(&snap.matrix, g_vis as u16);
            let cap_h = fb.rows.saturating_sub(fb.garbage_rows);
            let hold_u8 = snap.hold.map(|c| color_to_idx(c) as u8);
            let mut q: Vec<u8> = snap.queue.iter().map(|&c| color_to_idx(c) as u8).collect();
            let mut k_win = q.len();
            if bm.count_ones() == 1 {
                q.push(bm.trailing_zeros() as u8);
                k_win += 1;
            }
            let crn_seed = seed.wrapping_mul(1000003).wrapping_add(ds_tot as u64);

            // 1. Run BC-4 Formal (`M0_ContLocal_NoR`, `r_model = 53`)
            let ctx = GameContext {
                garbage_rows: Some(g_vis as u16),
                remaining_garbage: Some(53),
                next_bag_mask: Some(bm),
            };
            let t_b0 = thread_cpu_us();
            let bc4_res = ai_formal.search_with_ctx(&snap, ctx).unwrap();
            let bc4_cpu_ms = (thread_cpu_us().saturating_sub(t_b0) as f64) / 1000.0;
            let fp = bc4_res.best_place;
            let fo = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
            let bc4_rk = RootMoveKey {
                piece: fp.color_idx as u8,
                did_hold: fp.did_hold,
                cell_key: geom_cell_key(fo, fp.norm_i, fp.norm_j),
            };
            let mut top10_keys: HashSet<RootMoveKey> = HashSet::new();
            for &(ch, ni, nj, or_u8, dh, _sc) in ai_formal.last_top_candidates() {
                let p_idx = char_to_idx(ch);
                let oo = &fst.shapes[p_idx].orients[or_u8 as usize];
                top10_keys.insert(RootMoveKey {
                    piece: p_idx as u8,
                    did_hold: dh,
                    cell_key: geom_cell_key(oo, ni, nj),
                });
            }

            // 2. Run MathMidgameExpert
            let mres = run_math_midgame_expert(fst, pt, sm, &fb, hold_u8, &q, bm, k_win, crn_seed);

            let (disagree, in_top10, math_d, math_b, crn_bc4, crn_math, real_bc4, real_math) =
                if let Some((m_rk, m_inps, _m_sc, m_d, m_b)) = mres.best_root {
                    let dis = u8::from(m_rk != bc4_rk);
                    let in10 = u8::from(top10_keys.contains(&m_rk));
                    if dis == 1 {
                        // Find the matching (orient_r, norm_i, norm_j) for m_rk to run exact CRN 9L worlds
                        let mut m_gm_opt = None;
                        let mut tmp_m = Vec::new();
                        gen_geom_placements(fst, &fb, m_rk.piece, m_rk.did_hold, false, 0, &mut tmp_m);
                        for gm in tmp_m {
                            if gm.cell_key == m_rk.cell_key {
                                m_gm_opt = Some(gm);
                                break;
                            }
                        }
                        let mut sum_bc4 = 0usize;
                        let mut sum_math = 0usize;
                        if let Some(mgm) = m_gm_opt {
                            for w in 0..CRN_EVAL_WORLDS {
                                let ws = crn_seed.wrapping_add((w as u64 + 1) * 0x517C_C1B7_2722_0A95);
                                sum_bc4 += eval_crn_9l_world(
                                    fst, ai_fast, &fb, hold_u8, &q, bm,
                                    fp.color_idx as u8, fp.tf.2 as u8, fp.norm_i, fp.norm_j, fp.did_hold, ws,
                                );
                                sum_math += eval_crn_9l_world(
                                    fst, ai_fast, &fb, hold_u8, &q, bm,
                                    mgm.piece, mgm.orient_r, mgm.norm_i, mgm.norm_j, mgm.did_hold, ws,
                                );
                            }
                        }
                        let r_bc4 = eval_real_9l(&st, &tr, ai_fast, &bc4_res.inputs);
                        let r_math = eval_real_9l(&st, &tr, ai_fast, &m_inps);
                        (
                            dis, in10, m_d, m_b,
                            (sum_bc4 as f64) / (CRN_EVAL_WORLDS as f64),
                            (sum_math as f64) / (CRN_EVAL_WORLDS as f64),
                            r_bc4, r_math,
                        )
                    } else {
                        (0, 1, m_d, m_b, 0.0, 0.0, 0, 0)
                    }
                } else {
                    (0, 0, 0, 0, 0.0, 0.0, 0, 0)
                };

            rows.push(format!(
                "ROW,{},{},{},{},{},{},{},{},{},{},{},{},{},{:.3},{:.3},{:.3},{},{},{:.2},{:.2},{:.2}",
                seed, ds_tot, g_vis, cap_h, k_win,
                mres.n_roots, mres.n_exits, mres.nodes, mres.geom_unreach,
                math_d, math_b, disagree, in_top10,
                crn_bc4, crn_math, crn_math - crn_bc4,
                real_bc4, real_math,
                mres.cpu_ms, bc4_cpu_ms, t_wall.elapsed().as_secs_f64()
            ));
            next_tgt_idx += 1;
        }

        // Advance game with fast M0_ContLocal_NoR to harvest next midgame depth
        let ctx = GameContext {
            garbage_rows: Some(g_vis as u16),
            remaining_garbage: Some(53),
            next_bag_mask: Some(bm),
        };
        let mut mv = match ai_fast.search_with_ctx(&snap, ctx) {
            Some(r) => r.inputs,
            None => break,
        };
        assert_eq!(mv.pop(), Some(Input::HD));
        st.run(mv);
        let (_, ds) = st.hard_drop();
        pcs += 1;
        ds_tot += ds;
    }
    rows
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
                let mut ai_formal = FastAI::new(build_cfg(Arc::clone(&sm_ref), true));
                let mut ai_fast = FastAI::new(build_cfg(Arc::clone(&sm_ref), false));
                loop {
                    let idx = ni.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
                    if idx >= seeds_ref.len() {
                        break;
                    }
                    let rs = process_seed(seeds_ref[idx], fst_ref, pt_ref, &sm_ref, &mut ai_formal, &mut ai_fast);
                    or.lock().unwrap().extend(rs);
                }
            });
        }
    });

    println!("HDR,seed,ds_tot,g_vis,cap_h,k_win,n_roots,n_exits,nodes,geom_unreach,math_d,math_b,disagree,in_bc4_top10,crn_bc4_9l,crn_math_9l,delta_crn_9l,real_bc4_9l,real_math_9l,math_cpu_ms,bc4_cpu_ms,wall_s");
    let mut rs = out_rows.lock().unwrap();
    rs.sort();
    for r in rs.iter() {
        println!("{}", r);
    }
}
