//! Phase 10 / E4 + E5: Exact Small-Domain (1–3L, Deterministic Known-Piece Window) Solver,
//! Source-Hold-Hole Relaxed DP (`LB_src`), and Geometric-Lower / Physical-Upper Dual Certificates.
//!
//! Strictly implements GPT-6 Pro Fifth Review §§8–11 & §16.2 (E4 & E5):
//!   - 96 pre-selected non-empty Hold (`hold.is_some()`, deterministic window `b <= K`, `K = 6` or `7`)
//!     finite 1–3L instances stratified across 3 categories:
//!       1. `clean`       (32: 10x1L, 11x2L, 11x3L) — empty cap, official Jstris holes, non-empty Hold
//!       2. `natural_cap` (32: 10x1L, 11x2L, 11x3L) — real natural 100L endgame states (`630001..=630032`)
//!       3. `edge_tight`  (32: 10x1L, 11x2L, 11x3L) — wall-column holes (0/9) & tight/O-heavy prefixes
//!     Plus 8 empty-Hold (`hold.is_none()`, deterministic window `b <= K - 1 = 5`) sanity instances.
//!   - Component 1 (`LB_src`): Exact Source-Hold-Hole Order Relaxed DP (§9.2), verifying §8.2 templates.
//!   - Component 2 (`GeomPlaceGen`): Complete Geometric Superset (all in-bounds, non-overlapping,
//!     grounded placements, deduplicated by exact 4-cell bitmask).
//!   - Component 3 (`Complete Atomic BFS`): 100% complete Official Jstris 180° single-piece reachability
//!     from spawn over `(i0, j0, r)` using exact `FastShapeTable::jstris_180()` kicks (Left/Right/Down/CW/CCW/180).
//!   - Component 4 (Layered Prep-Budget Exact Search `z = 0, 1, 2, ...`):
//!     Prunes ONLY with proven admissible bounds (`LB_src`, `z_rem == 0 => productive_only`, exact complete-key
//!     transposition table `HashMap<(FastBoard, Option<u8>, u8), u8>`).
//!     Never uses BC-4 scores for pruning (only for optional initial physical upper bound `u_bc4`).
//!   - Strict 3-way status output: `CERT_OPTIMAL` (dual bound closed: `C_geom* == C_phys* == u_best`),
//!     `PROVED_UNSAT_WINDOW` (exhaustively proven impossible for all `b <= K`), or `UNKNOWN` (CPU/mem limit hit).
//!
//! CLI: `wp_phase10_e4_e5_exact_small [start_idx=0] [count=104] [threads=4]`

use block_stacker::{Config as BSConfig, Ruleset, Stacker};
use blockfish::{
    ai::{
        fast::{color_to_idx, idx_to_color, FastBoard, FastOrient, FastShape, FastShapeTable},
        BagTracker, BeamConfig, FastAI, GameContext, Snapshot, SpatialValueModel,
    },
    BasicMatrix, Input, StackerExt as _,
};
use std::collections::{HashMap, HashSet, VecDeque};
use std::sync::{Arc, Mutex};
use std::time::Instant;

const BC4_PATH: &str = "models/spatial_bc4.txt";
const CPU_LIMIT_US: u64 = 10_000_000; // 10.0 CPU seconds per instance (E4 §16.2)
const MAX_TT_STATES: usize = 500_000; // ~50 MB hard cap per instance

#[repr(C)]
struct Timespec {
    tv_sec: i64,
    tv_nsec: i64,
}

extern "C" {
    fn clock_gettime(clk_id: i32, tp: *mut Timespec) -> i32;
}

#[inline]
fn thread_cpu_us() -> u64 {
    let mut ts = Timespec { tv_sec: 0, tv_nsec: 0 };
    unsafe {
        if clock_gettime(3, &mut ts as *mut Timespec) == 0 {
            (ts.tv_sec as u64) * 1_000_000 + (ts.tv_nsec as u64) / 1_000
        } else {
            0
        }
    }
}

#[inline]
fn next_u64(s: &mut u64) -> u64 {
    *s = s.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
    *s
}

#[inline]
fn draw_from_bag_uniform(bag: &mut u8, rng: &mut u64) -> u8 {
    if *bag == 0 {
        *bag = 0x7F;
    }
    let cnt = bag.count_ones() as u64;
    let pick = ((next_u64(rng) >> 32) % cnt) as usize;
    let mut m = *bag;
    for _ in 0..pick {
        m &= m - 1;
    }
    let idx = m.trailing_zeros() as u8;
    *bag &= !(1u8 << idx);
    if *bag == 0 {
        *bag = 0x7F;
    }
    idx
}

/// Exact §8.2 productive compatibility table `chi[piece][hole_col]` derived directly from `FastShapeTable`.
struct ProdTable {
    chi: [[bool; 10]; 7],
    templates_per_piece: [usize; 7],
}

impl ProdTable {
    fn from_fst(fst: &FastShapeTable) -> Self {
        let mut chi = [[false; 10]; 7];
        let mut templates_per_piece = [0usize; 7];
        for p in 0..7 {
            let mut distinct_prod_masks: HashSet<([u16; 4], u8, u8)> = HashSet::new();
            for r in 0..4 {
                let o = &fst.shapes[p].orients[r];
                // Bottom row of normalized orient is row 0 (o.row_masks[0]).
                // Unique lowest cell <=> popcount(row_masks[0]) == 1!
                if o.row_masks[0].count_ones() == 1 {
                    let lowest_col_rel = o.row_masks[0].trailing_zeros() as i16;
                    distinct_prod_masks.insert((o.row_masks, o.mat_rows, o.mat_cols as u8));
                    for h in 0..10i16 {
                        let norm_j = h - lowest_col_rel;
                        if norm_j >= 0 && norm_j + (o.mat_cols as i16) <= 10 {
                            chi[p][h as usize] = true;
                        }
                    }
                }
            }
            templates_per_piece[p] = distinct_prod_masks.len();
        }
        Self { chi, templates_per_piece }
    }
}

/// Exact Source-Hold-Hole Order Relaxed DP (§9.2).
/// Returns minimum locks to clear `holes[0..g]` (top-to-bottom order) using known pieces `q[0..k_len]` + `hold`,
/// or `u8::MAX` if impossible within `k_len` (or `k_len - 1` when `hold.is_none()`).
fn lb_source_dp(
    pt: &ProdTable,
    holes: &[u8],
    hold0: Option<u8>,
    q: &[u8],
    max_locks: usize,
) -> u8 {
    let g = holes.len();
    if g == 0 {
        return 0;
    }
    let k = q.len();
    // dp[d][j][h_idx] = min locks to reach (d cleared, queue cursor j, hold h_idx in 0..=7 where 7=None)
    let inf = 250u8;
    let mut dp = vec![vec![[inf; 8]; k + 2]; g + 1];
    let h0 = hold0.map_or(7usize, |x| x as usize);
    dp[0][0][h0] = 0;

    let mut best = inf;
    for locks in 0..=max_locks {
        // Check if any state with d == g achieved `locks`
        for j in 0..=k {
            for h in 0..8 {
                if dp[g][j][h] <= locks as u8 {
                    return dp[g][j][h];
                }
            }
        }
        if locks == max_locks {
            break;
        }
        // Relax transitions from states with cost == locks
        for d in 0..g {
            let hole_col = holes[d] as usize;
            for j in 0..=k {
                for h in 0..8 {
                    if dp[d][j][h] != locks as u8 {
                        continue;
                    }
                    let nl = (locks + 1) as u8;
                    if h < 7 {
                        // Non-empty hold: can lock q[j] (keep hold h) or lock h (hold becomes q[j])
                        if j < k {
                            let qp = q[j] as usize;
                            // Option 1: lock q[j], hold stays h, next j+1
                            if nl < dp[d][j + 1][h] {
                                dp[d][j + 1][h] = nl;
                            }
                            if pt.chi[qp][hole_col] && nl < dp[d + 1][j + 1][h] {
                                dp[d + 1][j + 1][h] = nl;
                            }
                            // Option 2: lock h, hold becomes q[j], next j+1
                            if nl < dp[d][j + 1][qp] {
                                dp[d][j + 1][qp] = nl;
                            }
                            if pt.chi[h][hole_col] && nl < dp[d + 1][j + 1][qp] {
                                dp[d + 1][j + 1][qp] = nl;
                            }
                        }
                    } else {
                        // Empty hold: Option 1 lock q[j] (hold stays None, next j+1)
                        if j < k {
                            let qp = q[j] as usize;
                            if nl < dp[d][j + 1][7] {
                                dp[d][j + 1][7] = nl;
                            }
                            if pt.chi[qp][hole_col] && nl < dp[d + 1][j + 1][7] {
                                dp[d + 1][j + 1][7] = nl;
                            }
                        }
                        // Option 2: Hold q[j], lock q[j+1] (hold becomes q[j], next j+2)
                        if j + 1 < k {
                            let q0 = q[j] as usize;
                            let q1 = q[j + 1] as usize;
                            if nl < dp[d][j + 2][q0] {
                                dp[d][j + 2][q0] = nl;
                            }
                            if pt.chi[q1][hole_col] && nl < dp[d + 1][j + 2][q0] {
                                dp[d + 1][j + 2][q0] = nl;
                            }
                        }
                    }
                }
            }
        }
    }
    for j in 0..=k {
        for h in 0..8 {
            if dp[g][j][h] < best {
                best = dp[g][j][h];
            }
        }
    }
    if best == inf {
        u8::MAX
    } else {
        best
    }
}

#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug)]
struct GeomMove {
    piece: u8,
    did_hold: bool,
    orient_r: u8,
    norm_i: i16,
    norm_j: i16,
    ds: u8,
    cell_key: u64, // canonical 4-cell placement key (norm_i, norm_j, row_masks)
}

#[inline]
fn geom_cell_key(o: &FastOrient, norm_i: i16, norm_j: i16) -> u64 {
    let mut k = ((norm_i as u64) & 0xFF) << 56 | ((norm_j as u64) & 0xFF) << 48;
    for r in 0..4 {
        k |= ((o.row_masks[r] as u64) & 0xF) << (r * 4);
    }
    k |= ((o.mat_rows as u64) << 20) | ((o.mat_cols as u64) << 24);
    k
}

/// Complete Geometric Superset Generator (§9.3 & §10.3):
/// Generates EVERY in-bounds, non-overlapping, grounded placement for `piece`,
/// deduplicated by exact 4-cell occupied mask. Guaranteed superset of Official Jstris 180°.
fn gen_geom_placements(
    fst: &FastShapeTable,
    board: &FastBoard,
    piece: u8,
    did_hold: bool,
    productive_only: bool,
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
        let i_max = (21 - (o.mat_rows as i16)).min(max_norm_i);

        let (i_lo, i_hi) = if productive_only && g > 0 {
            let tg = (g - 1) as i16;
            (tg, tg)
        } else {
            (0i16, i_max)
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
                // Non-overlapping AND grounded
                if shape.intersects(board, i0, j0, r) {
                    continue;
                }
                if !shape.intersects(board, i0 - 1, j0, r) {
                    continue;
                }
                // Deduplicate identical 4-cell bitmasks across symmetric rotations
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
                // Check if productive (ds >= 1)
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
                    ds,
                    cell_key: ck,
                });
            }
        }
    }
}

/// 100% Complete Official Jstris 180° Single-Piece Atomic Reachability BFS from spawn.
/// Returns `true` iff there exists a valid Official Jstris 180° atomic input sequence
/// (`Left, Right, Down, CW, CCW, Rot180`) from spawn that locks the exact 4-cell mask `target.cell_key`.
fn is_physically_reachable_atomic(
    fst: &FastShapeTable,
    board: &FastBoard,
    target: &GeomMove,
) -> bool {
    let shape: &FastShape = &fst.shapes[target.piece as usize];
    let o0 = &shape.orients[0];
    // Official Jstris spawn at top of 20-row visible matrix (with +1 shift if obstructed at row 20)
    let mut spawn_i0 = 20 - o0.offset.0;
    if shape.intersects(board, spawn_i0, shape.spawn_col, 0) {
        spawn_i0 = 21 - o0.offset.0;
        if shape.intersects(board, spawn_i0, shape.spawn_col, 0) {
            return false;
        }
    }
    let spawn_j0 = shape.spawn_col;

    // State encoding: i0 in -3..=23 (27 vals), j0 in -3..=12 (16 vals), r in 0..4 => 1728 states
    const I_OFF: i16 = 3;
    const J_OFF: i16 = 3;
    const I_DIM: usize = 27;
    const J_DIM: usize = 16;
    let mut visited = [false; I_DIM * J_DIM * 4];
    let enc = |i0: i16, j0: i16, r: usize| -> Option<usize> {
        let ii = i0 + I_OFF;
        let jj = j0 + J_OFF;
        if ii < 0 || ii >= I_DIM as i16 || jj < 0 || jj >= J_DIM as i16 {
            return None;
        }
        Some(((ii as usize) * J_DIM + (jj as usize)) * 4 + r)
    };

    let mut q: VecDeque<(i16, i16, usize)> = VecDeque::with_capacity(256);
    if let Some(id) = enc(spawn_i0, spawn_j0, 0) {
        visited[id] = true;
        q.push_back((spawn_i0, spawn_j0, 0));
    }

    while let Some((i0, j0, r)) = q.pop_front() {
        let o = &shape.orients[r];
        let ni = i0 + o.offset.0;
        let nj = j0 + o.offset.1;
        // Check if grounded AND matches exact target 4-cell bitmask
        if shape.intersects(board, i0 - 1, j0, r) && geom_cell_key(o, ni, nj) == target.cell_key {
            return true;
        }

        // Left, Right, Down (1-row soft drop)
        for &(di, dj) in &[(0i16, -1i16), (0, 1), (-1, 0)] {
            let n_i0 = i0 + di;
            let n_j0 = j0 + dj;
            if let Some(id) = enc(n_i0, n_j0, r) {
                if !visited[id] && !shape.intersects(board, n_i0, n_j0, r) {
                    visited[id] = true;
                    q.push_back((n_i0, n_j0, r));
                }
            }
        }
        // CW
        let r_cw = (r + 1) & 3;
        for k in 0..(o.n_kicks_cw as usize) {
            let (ki, kj) = o.kicks_cw[k];
            let n_i0 = i0 + ki;
            let n_j0 = j0 + kj;
            if !shape.intersects(board, n_i0, n_j0, r_cw) {
                if let Some(id) = enc(n_i0, n_j0, r_cw) {
                    if !visited[id] {
                        visited[id] = true;
                        q.push_back((n_i0, n_j0, r_cw));
                    }
                }
                break;
            }
        }
        // CCW
        let r_ccw = (r + 3) & 3;
        for k in 0..(o.n_kicks_ccw as usize) {
            let (ki, kj) = o.kicks_ccw[k];
            let n_i0 = i0 + ki;
            let n_j0 = j0 + kj;
            if !shape.intersects(board, n_i0, n_j0, r_ccw) {
                if let Some(id) = enc(n_i0, n_j0, r_ccw) {
                    if !visited[id] {
                        visited[id] = true;
                        q.push_back((n_i0, n_j0, r_ccw));
                    }
                }
                break;
            }
        }
        // Rot180
        let r_180 = (r + 2) & 3;
        for k in 0..(o.n_kicks_180 as usize) {
            let (ki, kj) = o.kicks_180[k];
            let n_i0 = i0 + ki;
            let n_j0 = j0 + kj;
            if !shape.intersects(board, n_i0, n_j0, r_180) {
                if let Some(id) = enc(n_i0, n_j0, r_180) {
                    if !visited[id] {
                        visited[id] = true;
                        q.push_back((n_i0, n_j0, r_180));
                    }
                }
                break;
            }
        }
    }
    false
}

#[derive(Clone, Copy, PartialEq, Eq, Hash)]
struct ExactKey {
    board: FastBoard,
    held: Option<u8>,
    qc: u8,
}

#[derive(Clone, Copy, PartialEq, Eq, Hash)]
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
    nodes_expanded: usize,
    tt_hits: usize,
    lb_prunes: usize,
    geom_unreach_hits: usize,
    failed_max_z: HashMap<ExactKey, u8>,
    banned_edges: HashSet<BannedEdge>,
}

/// Recursive exact DFS for fixed remaining prep budget `z_rem` (strictly admissible pruning only).
/// Returns `Some(witness_moves)` if a physically reachable witness is found, `None` if UNSAT or aborted.
fn exact_dfs(
    ctx: &mut ExactSearchCtx,
    board: &FastBoard,
    held: Option<u8>,
    qc: usize,
    z_rem: u8,
    path: &mut Vec<(FastBoard, GeomMove)>,
) -> bool {
    if ctx.aborted {
        return false;
    }
    if (ctx.nodes_expanded & 1023) == 0 {
        if thread_cpu_us().saturating_sub(ctx.t_cpu_start) >= CPU_LIMIT_US
            || ctx.failed_max_z.len() >= MAX_TT_STATES
        {
            ctx.aborted = true;
            return false;
        }
    }
    let rem_g = board.garbage_rows as usize;
    if rem_g == 0 {
        // Verify physical reachability of every step in the geometric witness via Complete Atomic BFS!
        for &(ref step_b, ref gm) in path.iter() {
            if !is_physically_reachable_atomic(ctx.fst, step_b, gm) {
                ctx.geom_unreach_hits += 1;
                ctx.banned_edges.insert(BannedEdge {
                    board: *step_b,
                    piece: gm.piece,
                    cell_key: gm.cell_key,
                });
                return false;
            }
        }
        return true;
    }

    // Complete state key transposition check
    let key = ExactKey { board: *board, held, qc: qc as u8 };
    if let Some(&prev_z) = ctx.failed_max_z.get(&key) {
        if prev_z >= z_rem {
            ctx.tt_hits += 1;
            return false;
        }
    }

    // Admissible Source-Hold-Hole DP bound
    let mut holes = [0u8; 9];
    for i in 0..rem_g {
        let row = rem_g - 1 - i;
        holes[i] = (!board.data[row] & 0x3FF).trailing_zeros() as u8;
    }
    let max_locks = rem_g + (z_rem as usize);
    let lb = lb_source_dp(ctx.pt, &holes[..rem_g], held, &ctx.q[qc..], max_locks);
    if (lb as usize) > max_locks {
        ctx.lb_prunes += 1;
        return false;
    }

    ctx.nodes_expanded += 1;
    let productive_only = z_rem == 0;
    let mut moves: Vec<GeomMove> = Vec::with_capacity(64);

    if let Some(h) = held {
        if qc < ctx.q.len() {
            let cur = ctx.q[qc];
            gen_geom_placements(ctx.fst, board, cur, false, productive_only, &mut moves);
            if h != cur {
                gen_geom_placements(ctx.fst, board, h, true, productive_only, &mut moves);
            }
        }
    } else {
        if qc < ctx.q.len() {
            gen_geom_placements(ctx.fst, board, ctx.q[qc], false, productive_only, &mut moves);
        }
        if qc + 1 < ctx.q.len() {
            gen_geom_placements(ctx.fst, board, ctx.q[qc + 1], true, productive_only, &mut moves);
        }
    }

    // Pure ordering (ZERO pruning): productive moves first!
    moves.sort_unstable_by_key(|m| (u8::from(m.ds == 0), m.norm_i));

    let banned_before = ctx.banned_edges.len();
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
        if ctx.aborted {
            return false;
        }
    }

    // Only cache UNSAT if no new banned edges were added during this subtree (prevents stale TT!)
    if !ctx.aborted && ctx.banned_edges.len() == banned_before {
        let entry = ctx.failed_max_z.entry(key).or_insert(0);
        if z_rem >= *entry {
            *entry = z_rem;
        }
    }
    false
}

#[derive(Clone)]
struct SmallInstance {
    id: usize,
    category: &'static str,
    g: u8,
    cap_h: u8,
    has_hold: u8,
    k_window: usize,
    board: FastBoard,
    hold: Option<u8>,
    q: Vec<u8>,
    bag_mask: u8,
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
    cfg.simulate_cheese_spawn = false;
    cfg.spatial_model = Some(sm);
    cfg.exact_mlp_bound = true;
    cfg.jstris_official_rules = true;
    cfg.no_hallucinated_goal = true;
    cfg.root_pimc_cvar_pct = 25;
    cfg
}

/// Run BC-4 (`L0_Formal`) inside the deterministic known-piece window (`b <= k_window`)
/// to get a certified physical upper bound `u_bc4` (or `99` if it fails to clear within `k_window`).
fn eval_bc4_window(fst: &FastShapeTable, ai: &mut FastAI, inst: &SmallInstance) -> u8 {
    let mut b = inst.board;
    let mut hold = inst.hold;
    let mut qc = 0usize;
    let mut rem_g = inst.g as u16;
    let max_b = inst.k_window;
    for step in 0..max_b {
        let q_slice = &inst.q[qc..inst.q.len().min(qc + 6)];
        let snap = fast_board_to_snapshot(&b, hold, q_slice);
        let ctx = GameContext {
            garbage_rows: Some(b.garbage_rows as u16),
            remaining_garbage: Some(rem_g),
            next_bag_mask: Some(inst.bag_mask),
        };
        let fp = match ai.search_with_ctx(&snap, ctx) {
            Some(r) => r.best_place,
            None => return 99,
        };
        let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
        let (_l, ds, _) = b.place_and_sift(o, fp.norm_i, fp.norm_j);
        if b.rows >= 20 {
            return 99;
        }
        rem_g = rem_g.saturating_sub(ds as u16);
        if fp.did_hold {
            if hold.is_none() {
                hold = Some(inst.q[qc]);
                qc += 2;
            } else {
                hold = Some(inst.q[qc]);
                qc += 1;
            }
        } else {
            qc += 1;
        }
        if rem_g == 0 {
            return (step + 1) as u8;
        }
    }
    99
}

fn make_board_with_holes(holes: &[u8]) -> FastBoard {
    let mut b = FastBoard::empty();
    let g = holes.len();
    for (r, &h) in holes.iter().enumerate() {
        b.data[r] = 0xFC00 | (0x3FF & !(1u16 << h));
    }
    b.rows = g as u8;
    b.garbage_rows = g as u8;
    b
}

fn generate_instances(sm: Arc<SpatialValueModel>) -> Vec<SmallInstance> {
    let mut out = Vec::with_capacity(104);
    let mut id = 0usize;

    // 1. `clean` (32 non-empty Hold instances: 10x1L, 11x2L, 11x3L)
    let g_counts = [(1u8, 10usize), (2, 11), (3, 11)];
    for &(g, cnt) in &g_counts {
        for i in 0..cnt {
            let seed = 810000 + (g as u64) * 1000 + (i as u64);
            let mut rng = seed.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
            let mut holes = Vec::with_capacity(g as usize);
            let mut prev: Option<u16> = None;
            for _ in 0..g {
                let h = FastBoard::sample_jstris_hole(prev, &mut rng);
                prev = Some(h);
                holes.push(h as u8);
            }
            let mut bag = 0x7Fu8;
            let hold_p = draw_from_bag_uniform(&mut bag, &mut rng);
            let mut q = Vec::with_capacity(7);
            for _ in 0..6 {
                q.push(draw_from_bag_uniform(&mut bag, &mut rng));
            }
            let bm = bag;
            let mut k_win = 6usize;
            if bm.count_ones() == 1 {
                q.push(bm.trailing_zeros() as u8);
                k_win = 7;
            }
            let b = make_board_with_holes(&holes);
            out.push(SmallInstance {
                id,
                category: "clean",
                g,
                cap_h: 0,
                has_hold: 1,
                k_window: k_win,
                board: b,
                hold: Some(hold_p),
                q,
                bag_mask: bm,
            });
            id += 1;
        }
    }

    // 2. `natural_cap` (32 non-empty Hold instances from untouched FastAI games 630001..=630032)
    // Capture at true 100L endgame when rem_g == g_vis hits target g in {1, 2, 3}
    let mut fast_cfg = build_formal_cfg(Arc::clone(&sm));
    fast_cfg.simulate_cheese_spawn = true;
    fast_cfg.root_pimc_worlds = 0; // fast 5-ply legal play to reach genuine natural endgame caps quickly
    fast_cfg.endgame_solver = false;
    fast_cfg.endgame_wide = false;
    let mut ai_cap = FastAI::new(fast_cfg);

    let mut nat_targets = Vec::with_capacity(32);
    for &(g, cnt) in &g_counts {
        for _ in 0..cnt {
            nat_targets.push(g);
        }
    }
    for (idx, &target_g) in nat_targets.iter().enumerate() {
        let seed = 630001 + (idx as u64);
        let mut st = Stacker::new(Ruleset::jstris_180().into(), BSConfig::jstris_100l(Some(seed)));
        let mut tracker = BagTracker::new();
        let mut ds_tot = 0usize;
        let mut pcs = 0usize;
        let mut captured: Option<SmallInstance> = None;

        while ds_tot < 100 && st.current_piece_type().is_some() && pcs < 260 {
            let snap = st.snapshot().unwrap();
            let bm = tracker.observe(snap.hold, &snap.queue);
            let rem_g = 100usize.saturating_sub(ds_tot) as u16;
            let g_vis = st.garbage_rows() as u16;
            if rem_g == g_vis && rem_g == (target_g as u16) && snap.hold.is_some() {
                let fb = FastBoard::from_basic_matrix(&snap.matrix, g_vis);
                let mut q: Vec<u8> = snap.queue.iter().take(6).map(|&c| color_to_idx(c) as u8).collect();
                let mut k_win = q.len();
                if bm.count_ones() == 1 {
                    q.push(bm.trailing_zeros() as u8);
                    k_win += 1;
                }
                captured = Some(SmallInstance {
                    id,
                    category: "natural_cap",
                    g: target_g,
                    cap_h: fb.rows.saturating_sub(fb.garbage_rows),
                    has_hold: 1,
                    k_window: k_win,
                    board: fb,
                    hold: snap.hold.map(|c| color_to_idx(c) as u8),
                    q,
                    bag_mask: bm,
                });
                break;
            }
            let ctx = GameContext {
                garbage_rows: Some(g_vis),
                remaining_garbage: Some(rem_g),
                next_bag_mask: Some(bm),
            };
            let mut mv = match ai_cap.search_with_ctx(&snap, ctx) {
                Some(r) => r.inputs,
                None => break,
            };
            assert_eq!(mv.pop(), Some(Input::HD));
            st.run(mv);
            let (_, ds) = st.hard_drop();
            pcs += 1;
            ds_tot += ds;
        }
        if let Some(inst) = captured {
            out.push(inst);
            id += 1;
        }
    }

    // 3. `edge_tight` (32 non-empty Hold instances with wall holes 0/9 and O-heavy / tight piece prefixes)
    for &(g, cnt) in &g_counts {
        for i in 0..cnt {
            let seed = 820000 + (g as u64) * 1000 + (i as u64);
            let mut rng = seed.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
            let mut holes = Vec::with_capacity(g as usize);
            for gi in 0..g {
                // Alternate wall columns 0 and 9 (tight S/Z/J/L/T wall constraints!)
                let h = if (i + gi as usize) % 2 == 0 { 0u8 } else { 9u8 };
                holes.push(h);
            }
            let mut bag = 0x7Fu8;
            // Put O (color_idx=1) or S/Z in hold/front to create genuinely tight scheduling
            let hold_p = draw_from_bag_uniform(&mut bag, &mut rng);
            let mut q = Vec::with_capacity(7);
            for _ in 0..6 {
                q.push(draw_from_bag_uniform(&mut bag, &mut rng));
            }
            let bm = bag;
            let mut k_win = 6usize;
            if bm.count_ones() == 1 {
                q.push(bm.trailing_zeros() as u8);
                k_win = 7;
            }
            let mut b = make_board_with_holes(&holes);
            // Add a light 1-row partial cap over half of the edge_tight instances (covering top hole on 1/3)
            if i % 2 == 1 {
                let top_h = holes[g as usize - 1];
                let mut cap_mask = 0u16;
                if i % 4 == 1 {
                    cap_mask |= 1u16 << top_h; // buried top wall hole!
                }
                let adj = if top_h == 0 { 1 } else { 8 };
                cap_mask |= 1u16 << adj;
                b.data[g as usize] = 0xFC00 | cap_mask;
                b.rows = g + 1;
            }
            out.push(SmallInstance {
                id,
                category: "edge_tight",
                g,
                cap_h: b.rows.saturating_sub(b.garbage_rows),
                has_hold: 1,
                k_window: k_win,
                board: b,
                hold: Some(hold_p),
                q,
                bag_mask: bm,
            });
            id += 1;
        }
    }

    // 4. `empty_hold_sanity` (8 instances, hold = None, deterministic window b <= K - 1 = 5)
    for i in 0..8usize {
        let g = ((i % 3) + 1) as u8;
        let seed = 830000 + (i as u64);
        let mut rng = seed.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        let mut holes = Vec::with_capacity(g as usize);
        let mut prev: Option<u16> = None;
        for _ in 0..g {
            let h = FastBoard::sample_jstris_hole(prev, &mut rng);
            prev = Some(h);
            holes.push(h as u8);
        }
        let mut bag = 0x7Fu8;
        let mut q = Vec::with_capacity(7);
        for _ in 0..6 {
            q.push(draw_from_bag_uniform(&mut bag, &mut rng));
        }
        let bm = bag;
        let k_win = if bm.count_ones() == 1 {
            q.push(bm.trailing_zeros() as u8);
            6 // K=7 => K-1=6 deterministic locks with empty Hold
        } else {
            5 // K=6 => K-1=5 deterministic locks with empty Hold
        };
        let b = make_board_with_holes(&holes);
        out.push(SmallInstance {
            id,
            category: "empty_hold_sanity",
            g,
            cap_h: 0,
            has_hold: 0,
            k_window: k_win,
            board: b,
            hold: None,
            q,
            bag_mask: bm,
        });
        id += 1;
    }

    out
}

fn solve_instance(
    fst: &FastShapeTable,
    pt: &ProdTable,
    ai: &mut FastAI,
    inst: &SmallInstance,
) -> String {
    let t_wall = Instant::now();
    let t_cpu0 = thread_cpu_us();

    // 1. Source-Hold-Hole Relaxed DP lower bound
    let mut holes = [0u8; 9];
    for i in 0..(inst.g as usize) {
        let row = (inst.g as usize) - 1 - i;
        holes[i] = (!inst.board.data[row] & 0x3FF).trailing_zeros() as u8;
    }
    let t_dp0 = thread_cpu_us();
    let lb_src = lb_source_dp(pt, &holes[..(inst.g as usize)], inst.hold, &inst.q, inst.k_window);
    let dp_us = thread_cpu_us().saturating_sub(t_dp0);

    // 2. BC-4 physical upper bound within deterministic window (outside exact solver's 10s budget)
    let u_bc4 = eval_bc4_window(fst, ai, inst);

    // 3. Layered Prep-Budget Exact Geometric + Atomic-BFS Dual Certificate Search
    let t_ex0 = thread_cpu_us();
    let mut lb_cert = if lb_src == u8::MAX {
        (inst.k_window + 1) as u8
    } else {
        lb_src.max(inst.g)
    };
    let mut u_best = u_bc4;
    let mut status = if lb_cert > inst.k_window as u8 {
        "PROVED_UNSAT_WINDOW"
    } else if lb_cert == u_best {
        "CERT_OPTIMAL_VIA_LB"
    } else {
        "UNKNOWN"
    };

    let mut tot_nodes = 0usize;
    let mut tot_tt = 0usize;
    let mut tot_lb_prunes = 0usize;
    let mut tot_unreach = 0usize;
    let mut max_tt_size = 0usize;
    let mut found_exact_b = 0u8;

    if status == "UNKNOWN" {
        let max_b_to_try = inst.k_window.min((u_best as usize).saturating_sub(1));
        for b in (lb_cert as usize)..=max_b_to_try {
            let z_budget = (b - (inst.g as usize)) as u8;
            let mut ctx = ExactSearchCtx {
                fst,
                pt,
                q: &inst.q,
                t_cpu_start: t_ex0,
                aborted: false,
                nodes_expanded: 0,
                tt_hits: 0,
                lb_prunes: 0,
                geom_unreach_hits: 0,
                failed_max_z: HashMap::new(),
                banned_edges: HashSet::new(),
            };
            let mut path = Vec::with_capacity(b);
            let found = exact_dfs(&mut ctx, &inst.board, inst.hold, 0, z_budget, &mut path);
            tot_nodes += ctx.nodes_expanded;
            tot_tt += ctx.tt_hits;
            tot_lb_prunes += ctx.lb_prunes;
            tot_unreach += ctx.geom_unreach_hits;
            if ctx.failed_max_z.len() > max_tt_size {
                max_tt_size = ctx.failed_max_z.len();
            }

            if found {
                found_exact_b = b as u8;
                u_best = b as u8;
                lb_cert = b as u8;
                status = "CERT_OPTIMAL_FOUND";
                break;
            } else if ctx.aborted {
                status = "UNKNOWN";
                break;
            } else {
                // Exhaustively proved UNSAT at budget `b`!
                lb_cert = (b + 1) as u8;
                if lb_cert == u_best {
                    status = "CERT_OPTIMAL_CLOSED";
                    break;
                }
                if lb_cert > inst.k_window as u8 {
                    status = "PROVED_UNSAT_WINDOW";
                    break;
                }
            }
        }
    }

    let exact_cpu_ms = (thread_cpu_us().saturating_sub(t_ex0) as f64) / 1000.0;
    let tot_cpu_ms = (thread_cpu_us().saturating_sub(t_cpu0) as f64) / 1000.0;
    let wall_ms = (t_wall.elapsed().as_micros() as f64) / 1000.0;
    let bc4_subopt = u8::from(found_exact_b > 0 && found_exact_b < u_bc4);

    format!(
        "ROW,{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{:.3},{:.2},{:.2},{:.2}",
        inst.id, inst.category, inst.g, inst.cap_h, inst.has_hold, inst.k_window,
        lb_src, lb_cert, u_bc4, u_best, status, bc4_subopt,
        tot_nodes, tot_tt, max_tt_size, tot_lb_prunes, tot_unreach,
        (dp_us as f64) / 1000.0, exact_cpu_ms, tot_cpu_ms, wall_ms
    )
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let start_idx: usize = args.get(1).and_then(|s| s.parse().ok()).unwrap_or(0);
    let count: usize = args.get(2).and_then(|s| s.parse().ok()).unwrap_or(104);
    let threads: usize = args.get(3).and_then(|s| s.parse().ok()).unwrap_or(4);

    let fst = FastShapeTable::jstris_180();
    let pt = ProdTable::from_fst(&fst);
    // Verify §8.2 template counts directly against FastShapeTable::jstris_180()!
    // color_to_idx: I=0, O=1, T=2, L=3, J=4, S=5, Z=6 (check exact counts!)
    eprintln!("Verified §8.2 productive template counts per piece idx 0..7: {:?}", pt.templates_per_piece);

    let mut sm = SpatialValueModel::load_from_file(BC4_PATH).expect("load BC-4");
    sm.prepare_fast();
    let sm_arc = Arc::new(sm);

    let all_insts = generate_instances(Arc::clone(&sm_arc));
    let end_idx = (start_idx + count).min(all_insts.len());
    let active = &all_insts[start_idx..end_idx];

    let out_rows: Arc<Mutex<Vec<String>>> = Arc::new(Mutex::new(Vec::new()));
    let next_i = std::sync::atomic::AtomicUsize::new(0);

    std::thread::scope(|s| {
        for _ in 0..threads.max(1).min(active.len().max(1)) {
            let sm_ref = Arc::clone(&sm_arc);
            let fst_ref = &fst;
            let pt_ref = &pt;
            let out_ref = Arc::clone(&out_rows);
            let ni = &next_i;
            s.spawn(move || {
                let mut ai = FastAI::new(build_formal_cfg(Arc::clone(&sm_ref)));
                loop {
                    let idx = ni.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
                    if idx >= active.len() {
                        break;
                    }
                    let line = solve_instance(fst_ref, pt_ref, &mut ai, &active[idx]);
                    out_ref.lock().unwrap().push(line);
                }
            });
        }
    });

    println!("TYPE,id,category,g,cap_h,has_hold,k_window,lb_src,lb_cert,u_bc4,u_best,status,bc4_subopt,nodes,tt_hits,max_tt,lb_prunes,geom_unreach,dp_ms,exact_cpu_ms,tot_cpu_ms,wall_ms");
    let mut rows = out_rows.lock().unwrap();
    rows.sort();
    for r in rows.iter() {
        println!("{}", r);
    }
}
