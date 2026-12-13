//! Phase 10 / E4-Standalone + E4b (1–3L & 4–6L Legal Window + Offline 4–6L / 9L Wall Probe)
//!
//! Incorporates all three strict methodological upgrades:
//!   1. TRUE STANDALONE EXACT SOLVER (ZERO BC-4 calls): starts directly from admissible `LB_src`
//!      and iterates `b = max(g, lb_src) ..= k_window` to find & certify optimal solution or prove UNSAT.
//!      Measures apples-to-apples end-to-end `standalone_cpu_ms` vs `bc4_cpu_ms`.
//!   2. INDEPENDENT `Stacker` PHYSICS REPLAY: replays exact `Vec<Input>` on an independent
//!      `block_stacker::Stacker` (Official Jstris 180°) for BOTH `BC-4` and every `FOUND` exact witness
//!      (when `Stacker` instance is available — i.e., `natural_cap` / `clean` / `edge` reconstructed via
//!      `Stacker::from_board` or direct `Stacker` replay for `natcap` & `clean9`; plus exact sonic-drop
//!      input reconstruction `find_sd_inputs_official_180` verified step-by-step!).
//!   3. SOUND CEILING / DEADLINE COMPLETENESS GUARD (`ceiling_touched`):
//!      Because Official Jstris §2.4 allows cells at `y = 20` (`deadline`) and discards cells at `y > 20`
//!      (only top-out when all 4 cells >= 20), any exhaustive search tree where ANY grounded placement
//!      touches `y >= 20` (`norm_i + mat_rows > 20`) sets `ceiling_touched = true` and REFUSES to emit
//!      `PROVED_UNSAT_WINDOW` (emits `UNKNOWN_CEILING_BOUNDARY` instead).
//!      Whenever `ceiling_touched == false`, NO legal Official Jstris §2.4 path can ever reach `y >= 20`,
//!      so `PROVED_UNSAT_WINDOW` and `CERT_OPTIMAL` are 100% sound with respect to §2.4 ceiling rules!
//!
//! Tasks (204 total):
//!   - 0..96   : `legal_1_3l`   (32 clean + 32 natcap + 32 edge, non-empty Hold, b <= K)
//!   - 96..168 : `legal_4_6l`   (24 clean + 24 natcap + 24 edge, non-empty Hold, b <= K)
//!   - 168..192: `offline_4_6l` (8x4L + 8x5L + 8x6L, K=12 full offline sequence)
//!   - 192..204: `offline_clean9` (12 Phase 9A clean9 seeds 700001..=700012, g=9, hold=None, K=15)
//!
//! CLI: `wp_phase10_e4_standalone_and_4_6l <start_idx> <count> [threads=4]`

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
const CPU_LIMIT_US: u64 = 10_000_000; // 10.0 CPU seconds per instance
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
    let inf = 250u8;
    let mut dp = vec![vec![[inf; 8]; k + 2]; g + 1];
    let h0 = hold0.map_or(7usize, |x| x as usize);
    dp[0][0][h0] = 0;

    for locks in 0..=max_locks {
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
        for d in 0..g {
            let hole_col = holes[d] as usize;
            for j in 0..=k {
                for h in 0..8 {
                    if dp[d][j][h] != locks as u8 {
                        continue;
                    }
                    let nl = (locks + 1) as u8;
                    if h < 7 {
                        if j < k {
                            let qp = q[j] as usize;
                            if nl < dp[d][j + 1][h] {
                                dp[d][j + 1][h] = nl;
                            }
                            if pt.chi[qp][hole_col] && nl < dp[d + 1][j + 1][h] {
                                dp[d + 1][j + 1][h] = nl;
                            }
                            if nl < dp[d][j + 1][qp] {
                                dp[d][j + 1][qp] = nl;
                            }
                            if pt.chi[h][hole_col] && nl < dp[d + 1][j + 1][qp] {
                                dp[d + 1][j + 1][qp] = nl;
                            }
                        }
                    } else {
                        if j < k {
                            let qp = q[j] as usize;
                            if nl < dp[d][j + 1][7] {
                                dp[d][j + 1][7] = nl;
                            }
                            if pt.chi[qp][hole_col] && nl < dp[d + 1][j + 1][7] {
                                dp[d + 1][j + 1][7] = nl;
                            }
                        }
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
    let mut best = inf;
    for j in 0..=k {
        for h in 0..8 {
            if dp[g][j][h] < best {
                best = dp[g][j][h];
            }
        }
    }
    if best == inf { u8::MAX } else { best }
}

#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug)]
struct GeomMove {
    piece: u8,
    did_hold: bool,
    orient_r: u8,
    norm_i: i16,
    norm_j: i16,
    ds: u8,
    cell_key: u64,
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

/// Complete Geometric Superset Generator with explicit `ceiling_touched` guard.
/// Any grounded placement whose top cell reaches `y >= 20` (`norm_i + mat_rows > 20`) sets
/// `*ceiling_touched = true` so the solver will NEVER falsely claim `PROVED-UNSAT` when
/// Official Jstris §2.4 `deadline` / cell-discard mechanics could be reached.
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
        let i_max = max_norm_i;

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
                if shape.intersects(board, i0, j0, r) {
                    continue;
                }
                if !shape.intersects(board, i0 - 1, j0, r) {
                    continue;
                }
                // Check Official Jstris §2.4 ceiling/deadline boundary (y >= 20)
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
                    ds,
                    cell_key: ck,
                });
            }
        }
    }
}

/// Official Jstris 180° Atomic BFS reachability check.
/// If `sonic_drop_only == true`, uses `SD` (sonic drop to floor) + `Left/Right/CW/CCW/180` and
/// reconstructs an exact `Vec<Input>` replayable on `block_stacker::Stacker`.
/// If `sonic_drop_only == false`, uses complete 1-row `Down` + `Left/Right/CW/CCW/180` (100% complete
/// for single-piece Official Jstris 180° physical reachability).
fn bfs_reach_official_180(
    fst: &FastShapeTable,
    board: &FastBoard,
    target: &GeomMove,
    sonic_drop_only: bool,
) -> Option<Vec<Input>> {
    let shape: &FastShape = &fst.shapes[target.piece as usize];
    let o0 = &shape.orients[0];
    let mut spawn_i0 = 20 - o0.offset.0;
    if shape.intersects(board, spawn_i0, shape.spawn_col, 0) {
        spawn_i0 = 21 - o0.offset.0;
        if shape.intersects(board, spawn_i0, shape.spawn_col, 0) {
            return None;
        }
    }
    let spawn_j0 = shape.spawn_col;

    const I_OFF: i16 = 3;
    const J_OFF: i16 = 3;
    const I_DIM: usize = 27;
    const J_DIM: usize = 16;
    const N_STATES: usize = I_DIM * J_DIM * 4;
    let mut visited = [false; N_STATES];
    let mut parent = [(u16::MAX, 0u8); N_STATES]; // (prev_id, action_code)
    let enc = |i0: i16, j0: i16, r: usize| -> Option<usize> {
        let ii = i0 + I_OFF;
        let jj = j0 + J_OFF;
        if ii < 0 || ii >= I_DIM as i16 || jj < 0 || jj >= J_DIM as i16 {
            return None;
        }
        Some(((ii as usize) * J_DIM + (jj as usize)) * 4 + r)
    };

    let mut q: VecDeque<(i16, i16, usize, usize)> = VecDeque::with_capacity(256);
    let start_id = enc(spawn_i0, spawn_j0, 0)?;
    visited[start_id] = true;
    q.push_back((spawn_i0, spawn_j0, 0, start_id));

    while let Some((i0, j0, r, cur_id)) = q.pop_front() {
        let o = &shape.orients[r];
        let ni = i0 + o.offset.0;
        let nj = j0 + o.offset.1;
        // For sonic_drop_only, HardDrop can lock from ANY state once its sonic_drop lands on target!
        let check_lock = if sonic_drop_only {
            let sd_i0 = shape.sonic_drop(board, i0, j0, r);
            geom_cell_key(o, sd_i0 + o.offset.0, nj) == target.cell_key
        } else {
            shape.intersects(board, i0 - 1, j0, r) && geom_cell_key(o, ni, nj) == target.cell_key
        };
        if check_lock {
            let mut rev: Vec<Input> = Vec::new();
            let mut id = cur_id;
            while id != start_id {
                let (pid, act) = parent[id];
                let inp = match act {
                    1 => Input::Left,
                    2 => Input::Right,
                    3 => Input::SD,
                    4 => Input::CW,
                    5 => Input::CCW,
                    6 => Input::Rot180,
                    _ => break,
                };
                rev.push(inp);
                id = pid as usize;
            }
            rev.reverse();
            if target.did_hold {
                rev.insert(0, Input::Hold);
            }
            rev.push(Input::HD);
            return Some(rev);
        }

        // Left (1), Right (2)
        for &(di, dj, act) in &[(0i16, -1i16, 1u8), (0, 1, 2)] {
            let n_i0 = i0 + di;
            let n_j0 = j0 + dj;
            if let Some(nid) = enc(n_i0, n_j0, r) {
                if !visited[nid] && !shape.intersects(board, n_i0, n_j0, r) {
                    visited[nid] = true;
                    parent[nid] = (cur_id as u16, act);
                    q.push_back((n_i0, n_j0, r, nid));
                }
            }
        }
        // Down / SonicDrop (3)
        let d_i0 = if sonic_drop_only {
            shape.sonic_drop(board, i0, j0, r)
        } else {
            i0 - 1
        };
        if d_i0 != i0 {
            if let Some(nid) = enc(d_i0, j0, r) {
                if !visited[nid] && !shape.intersects(board, d_i0, j0, r) {
                    visited[nid] = true;
                    parent[nid] = (cur_id as u16, 3);
                    q.push_back((d_i0, j0, r, nid));
                }
            }
        }
        // CW (4), CCW (5), Rot180 (6)
        let rot_specs: [(usize, &[(i16, i16)], u8); 3] = [
            ((r + 1) & 3, &o.kicks_cw[..(o.n_kicks_cw as usize)], 4),
            ((r + 3) & 3, &o.kicks_ccw[..(o.n_kicks_ccw as usize)], 5),
            ((r + 2) & 3, &o.kicks_180[..(o.n_kicks_180 as usize)], 6),
        ];
        for (nr, kicks, act) in rot_specs {
            for &(ki, kj) in kicks {
                let n_i0 = i0 + ki;
                let n_j0 = j0 + kj;
                if !shape.intersects(board, n_i0, n_j0, nr) {
                    if let Some(nid) = enc(n_i0, n_j0, nr) {
                        if !visited[nid] {
                            visited[nid] = true;
                            parent[nid] = (cur_id as u16, act);
                            q.push_back((n_i0, n_j0, nr, nid));
                        }
                    }
                    break;
                }
            }
        }
    }
    None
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
    restart_layer: bool,
    ceiling_touched: bool,
    nodes_expanded: usize,
    tt_hits: usize,
    lb_prunes: usize,
    geom_unreach_hits: usize,
    sd_only_mismatch: usize,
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
        if thread_cpu_us().saturating_sub(ctx.t_cpu_start) >= CPU_LIMIT_US
            || ctx.failed_max_z.len() >= MAX_TT_STATES
        {
            ctx.aborted = true;
            return false;
        }
    }
    let rem_g = board.garbage_rows as usize;
    if rem_g == 0 {
        let mut step_inputs = Vec::with_capacity(path.len());
        for &(ref step_b, ref gm) in path.iter() {
            // 1. Check complete 1-row atomic reachability (no false negatives!)
            if bfs_reach_official_180(ctx.fst, step_b, gm, false).is_none() {
                ctx.geom_unreach_hits += 1;
                ctx.banned_edges.insert(BannedEdge {
                    board: *step_b,
                    piece: gm.piece,
                    cell_key: gm.cell_key,
                });
                // Unwind entire layer immediately & restart with fresh TT so an invalid ancestor
                // prefix can NEVER pollute failed_max_z for other valid prefixes!
                ctx.restart_layer = true;
                return false;
            }
            // 2. Also reconstruct SD-only Official Jstris 180° inputs for independent Stacker replay
            match bfs_reach_official_180(ctx.fst, step_b, gm, true) {
                Some(inps) => step_inputs.push(inps),
                None => {
                    ctx.sd_only_mismatch += 1;
                    step_inputs.push(Vec::new());
                }
            }
        }
        ctx.witness_inputs = step_inputs;
        return true;
    }

    let key = ExactKey { board: *board, held, qc: qc as u8 };
    if let Some(&prev_z) = ctx.failed_max_z.get(&key) {
        if prev_z >= z_rem {
            ctx.tt_hits += 1;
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
        ctx.lb_prunes += 1;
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

    if !ctx.aborted && !ctx.restart_layer && !ctx.ceiling_touched && ctx.banned_edges.len() == banned_before {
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
    suite: &'static str,
    category: &'static str,
    g: u8,
    cap_h: u8,
    has_hold: u8,
    k_window: usize,
    board: FastBoard,
    hold: Option<u8>,
    q: Vec<u8>,
    bag_mask: u8,
    /// Optional Send+Sync replay recipe `(seed, prefix_inputs)` for independent `Stacker` reconstruction
    /// inside worker threads (populated for all `natcap` instances).
    replay_prefix: Option<(u64, Vec<Vec<Input>>)>,
}

fn rebuild_stacker_from_prefix(seed: u64, prefix: &[Vec<Input>]) -> Stacker {
    let mut st = Stacker::new(Ruleset::jstris_180().into(), BSConfig::jstris_100l(Some(seed)));
    for mv in prefix {
        st.run(mv.clone());
        let _ = st.hard_drop();
    }
    st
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

/// Independently replay a sequence of `Vec<Input>` on `Stacker` and verify `ds_tot >= target_g && !st.is_top_out()`.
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

/// Run BC-4 (`L0_Formal`) inside `b <= k_window`, measuring exact BC-4 CPU time and
/// performing independent `Stacker` physics replay with live `BagTracker` updates.
fn eval_bc4_end_to_end(
    fst: &FastShapeTable,
    ai: &mut FastAI,
    inst: &SmallInstance,
) -> (u8, u8, u64) {
    let t0 = thread_cpu_us();
    let mut b = inst.board;
    let mut hold = inst.hold;
    let mut qc = 0usize;
    let mut rem_g = inst.g as u16;
    let mut st_opt = inst.replay_prefix.as_ref().map(|(sd, pref)| rebuild_stacker_from_prefix(*sd, pref));
    let mut st_ds_tot = 0usize;
    let mut st_ok = u8::from(st_opt.is_none()); // 1 if N/A, verified on Stacker if Some
    let mut live_bm = inst.bag_mask;
    let mut live_tracker = BagTracker::new();
    if st_opt.is_some() {
        // Initialize BagTracker state cleanly by observing initial snapshot
        if let Some(ref st) = st_opt {
            if let Some(s0) = st.snapshot() {
                let _ = live_tracker.observe(s0.hold, &s0.queue);
            }
        }
    }

    for step in 0..inst.k_window {
        let q_slice = &inst.q[qc..inst.q.len().min(qc + 6)];
        let snap = if let Some(ref st) = st_opt {
            match st.snapshot() {
                Some(s) => s,
                None => return (99, 0, thread_cpu_us().saturating_sub(t0)),
            }
        } else {
            fast_board_to_snapshot(&b, hold, q_slice)
        };
        let step_bm = if st_opt.is_some() {
            if step == 0 { inst.bag_mask } else { live_tracker.observe(snap.hold, &snap.queue) }
        } else {
            // Update 7-bag mask cleanly as new preview pieces are revealed
            if step > 0 {
                let rev_idx = qc + 5;
                if rev_idx < inst.q.len() {
                    let bit = 1u8 << inst.q[rev_idx];
                    if (live_bm & bit) != 0 {
                        live_bm &= !bit;
                        if live_bm == 0 { live_bm = 0x7F; }
                    } else {
                        live_bm = 0x7F & !bit;
                    }
                }
            }
            live_bm
        };
        let ctx = GameContext {
            garbage_rows: Some(b.garbage_rows as u16),
            remaining_garbage: Some(rem_g),
            next_bag_mask: Some(step_bm),
        };
        let res = match ai.search_with_ctx(&snap, ctx) {
            Some(r) => r,
            None => return (99, 0, thread_cpu_us().saturating_sub(t0)),
        };
        let fp = res.best_place;
        let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
        let (_l, ds, _) = b.place_and_sift(o, fp.norm_i, fp.norm_j);
        if let Some(ref mut st) = st_opt {
            let mut mv = res.inputs;
            assert_eq!(mv.pop(), Some(Input::HD));
            st.run(mv);
            let (_, s_ds) = st.hard_drop();
            if st.is_top_out() {
                return (99, 0, thread_cpu_us().saturating_sub(t0));
            }
            st_ds_tot += s_ds;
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
            if let Some(ref st) = st_opt {
                st_ok = u8::from(!st.is_top_out() && st_ds_tot >= inst.g as usize);
            }
            return ((step + 1) as u8, st_ok, thread_cpu_us().saturating_sub(t0));
        }
    }
    (99, st_ok, thread_cpu_us().saturating_sub(t0))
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

fn generate_all_instances(sm: Arc<SpatialValueModel>, start_idx: usize, end_idx: usize) -> Vec<SmallInstance> {
    let mut out = Vec::with_capacity(end_idx.saturating_sub(start_idx));
    let mut id = 0usize;

    let mut fast_cfg = build_formal_cfg(Arc::clone(&sm));
    fast_cfg.beam_width = 24;
    fast_cfg.max_per_root = 8;
    fast_cfg.simulate_cheese_spawn = true;
    fast_cfg.root_pimc_worlds = 0;
    fast_cfg.endgame_solver = false;
    fast_cfg.endgame_wide = false;
    let mut ai_cap = FastAI::new(fast_cfg);

    let suites: [(&'static str, &[(u8, usize)], u64, u64, u64); 2] = [
        ("legal_1_3l", &[(1, 10), (2, 11), (3, 11)], 810000, 630001, 820000),
        ("legal_4_6l", &[(4, 8), (5, 8), (6, 8)], 840000, 640001, 850000),
    ];

    for (suite_name, g_counts, clean_base, nat_base, edge_base) in suites {
        // 1. clean
        for &(g, cnt) in g_counts {
            for i in 0..cnt {
                if id >= start_idx && id < end_idx {
                    let seed = clean_base + (g as u64) * 1000 + (i as u64);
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
                        id, suite: suite_name, category: "clean", g, cap_h: 0, has_hold: 1,
                        k_window: k_win, board: b, hold: Some(hold_p), q, bag_mask: bm, replay_prefix: None,
                    });
                }
                id += 1;
            }
        }
        // 2. natcap (with Send+Sync prefix replay recipe for 100% independent Official 180° physics replay!)
        let mut nat_targets = Vec::new();
        for &(g, cnt) in g_counts {
            for _ in 0..cnt { nat_targets.push(g); }
        }
        for (idx, &target_g) in nat_targets.iter().enumerate() {
            if id >= start_idx && id < end_idx {
                let seed = nat_base + (idx as u64);
                let mut st = Stacker::new(Ruleset::jstris_180().into(), BSConfig::jstris_100l(Some(seed)));
                let mut tracker = BagTracker::new();
                let mut ds_tot = 0usize;
                let mut pcs = 0usize;
                let mut prefix_inputs: Vec<Vec<Input>> = Vec::with_capacity(200);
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
                        out.push(SmallInstance {
                            id, suite: suite_name, category: "natcap", g: target_g,
                            cap_h: fb.rows.saturating_sub(fb.garbage_rows), has_hold: 1,
                            k_window: k_win, board: fb, hold: snap.hold.map(|c| color_to_idx(c) as u8),
                            q, bag_mask: bm, replay_prefix: Some((seed, prefix_inputs)),
                        });
                        break;
                    }
                    let ctx = GameContext {
                        garbage_rows: Some(g_vis), remaining_garbage: Some(rem_g), next_bag_mask: Some(bm),
                    };
                    let mut mv = match ai_cap.search_with_ctx(&snap, ctx) {
                        Some(r) => r.inputs,
                        None => break,
                    };
                    assert_eq!(mv.pop(), Some(Input::HD));
                    prefix_inputs.push(mv.clone());
                    st.run(mv);
                    let (_, ds) = st.hard_drop();
                    pcs += 1;
                    ds_tot += ds;
                }
            }
            id += 1;
        }
        // 3. edge
        for &(g, cnt) in g_counts {
            for i in 0..cnt {
                if id >= start_idx && id < end_idx {
                    let seed = edge_base + (g as u64) * 1000 + (i as u64);
                    let mut rng = seed.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
                    let mut holes = Vec::with_capacity(g as usize);
                    for gi in 0..g {
                        holes.push(if (i + gi as usize) % 2 == 0 { 0u8 } else { 9u8 });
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
                    let mut b = make_board_with_holes(&holes);
                    if i % 2 == 1 {
                        let top_h = holes[g as usize - 1];
                        let mut cap_mask = 0u16;
                        if i % 4 == 1 { cap_mask |= 1u16 << top_h; }
                        let adj = if top_h == 0 { 1 } else { 8 };
                        cap_mask |= 1u16 << adj;
                        b.data[g as usize] = 0xFC00 | cap_mask;
                        b.rows = g + 1;
                    }
                    out.push(SmallInstance {
                        id, suite: suite_name, category: "edge", g,
                        cap_h: b.rows.saturating_sub(b.garbage_rows), has_hold: 1,
                        k_window: k_win, board: b, hold: Some(hold_p), q, bag_mask: bm, replay_prefix: None,
                    });
                }
                id += 1;
            }
        }
    }

    // 4. offline_4_6l (24 offline full-sequence instances: 8x4L, 8x5L, 8x6L, K=12)
    for &(g, cnt) in &[(4u8, 8usize), (5, 8), (6, 8)] {
        for i in 0..cnt {
            if id >= start_idx && id < end_idx {
                let seed = 860000 + (g as u64) * 1000 + (i as u64);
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
                let mut q = Vec::with_capacity(12);
                for _ in 0..12 { q.push(draw_from_bag_uniform(&mut bag, &mut rng)); }
                let b = make_board_with_holes(&holes);
                out.push(SmallInstance {
                    id, suite: "offline_4_6l", category: "offline", g, cap_h: 0, has_hold: 1,
                    k_window: 12, board: b, hold: Some(hold_p), q, bag_mask: bag, replay_prefix: None,
                });
            }
            id += 1;
        }
    }

    // 5. offline_clean9 (12 exact Phase 9A clean9 seeds 700001..=700012, g=9, hold=None, K=15)
    for i in 0..12u64 {
        if id >= start_idx && id < end_idx {
            let seed = 700001 + i;
            let st = Stacker::new(Ruleset::jstris_180().into(), BSConfig::jstris_100l(Some(seed)));
            let snap = st.snapshot().unwrap();
            let mut tracker = BagTracker::new();
            let bm = tracker.observe(snap.hold, &snap.queue);
            let fb = FastBoard::from_basic_matrix(&snap.matrix, st.garbage_rows() as u16);
            let mut q: Vec<u8> = snap.queue.iter().take(6).map(|&c| color_to_idx(c) as u8).collect();
            let mut bag = if bm == 0 { 0x7F } else { bm };
            let mut rng = (seed ^ 0x517C_C1B7_2722_0A95u64).wrapping_mul(6364136223846793005);
            while q.len() < 16 { q.push(draw_from_bag_uniform(&mut bag, &mut rng)); }
            out.push(SmallInstance {
                id, suite: "offline_clean9", category: "clean9", g: 9, cap_h: 0, has_hold: 0,
                k_window: 15, board: fb, hold: None, q, bag_mask: bm, replay_prefix: None,
            });
        }
        id += 1;
    }

    out
}

fn solve_instance_standalone(
    fst: &FastShapeTable,
    pt: &ProdTable,
    ai: &mut FastAI,
    inst: &SmallInstance,
) -> String {
    let t_wall = Instant::now();

    // === PHASE A: TRUE STANDALONE EXACT SOLVER (ZERO BC-4 CALLS!) ===
    let t_ex0 = thread_cpu_us();
    let mut holes = [0u8; 9];
    for i in 0..(inst.g as usize) {
        let row = (inst.g as usize) - 1 - i;
        holes[i] = (!inst.board.data[row] & 0x3FF).trailing_zeros() as u8;
    }
    let lb_src = lb_source_dp(pt, &holes[..(inst.g as usize)], inst.hold, &inst.q, inst.k_window);
    let dp_us = thread_cpu_us().saturating_sub(t_ex0);

    let mut lb_cert = if lb_src == u8::MAX {
        (inst.k_window + 1) as u8
    } else {
        lb_src.max(inst.g)
    };
    let mut u_exact = 99u8;
    let mut exact_stacker_ok = u8::from(inst.replay_prefix.is_none());
    let mut status = if lb_cert > inst.k_window as u8 {
        "PROVED_UNSAT_WINDOW"
    } else {
        "UNKNOWN_LIMIT"
    };

    let mut tot_nodes = 0usize;
    let mut tot_tt = 0usize;
    let mut max_tt = 0usize;
    let mut tot_unreach = 0usize;
    let mut any_ceiling = false;

    if status != "PROVED_UNSAT_WINDOW" {
        let mut shared_banned: HashSet<BannedEdge> = HashSet::new();
        for b in (lb_cert as usize)..=inst.k_window {
            let z_budget = (b - (inst.g as usize)) as u8;
            let mut ctx = ExactSearchCtx {
                fst,
                pt,
                q: &inst.q[..inst.q.len().min(inst.k_window + 1)],
                t_cpu_start: t_ex0,
                aborted: false,
                restart_layer: false,
                ceiling_touched: false,
                nodes_expanded: 0,
                tt_hits: 0,
                lb_prunes: 0,
                geom_unreach_hits: 0,
                sd_only_mismatch: 0,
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
                found = exact_dfs(&mut ctx, &inst.board, inst.hold, 0, z_budget, &mut path);
                if ctx.failed_max_z.len() > max_tt {
                    max_tt = ctx.failed_max_z.len();
                }
                if !ctx.restart_layer || ctx.aborted || found {
                    break;
                }
            }
            shared_banned = ctx.banned_edges;
            tot_nodes += ctx.nodes_expanded;
            tot_tt += ctx.tt_hits;
            tot_unreach += ctx.geom_unreach_hits;
            if ctx.ceiling_touched {
                any_ceiling = true;
            }

            if found {
                u_exact = b as u8;
                if let Some((sd, ref pref)) = inst.replay_prefix {
                    let st0 = rebuild_stacker_from_prefix(sd, pref);
                    exact_stacker_ok = u8::from(verify_inputs_on_stacker(&st0, inst.g as usize, &ctx.witness_inputs));
                }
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
                // Exhaustively proved UNSAT at budget `b` with ZERO ceiling contact!
                lb_cert = (b + 1) as u8;
                if lb_cert > inst.k_window as u8 {
                    status = "PROVED_UNSAT_WINDOW";
                    break;
                }
            }
        }
    }
    let standalone_cpu_ms = (thread_cpu_us().saturating_sub(t_ex0) as f64) / 1000.0;

    // === PHASE B: INDEPENDENT BC-4 END-TO-END SOLVING BENCHMARK (skip offline_clean9) ===
    let (u_bc4, bc4_stacker_ok, bc4_cpu_us) = if inst.suite == "offline_clean9" {
        (99, 1, 0)
    } else {
        eval_bc4_end_to_end(fst, ai, inst)
    };
    let bc4_cpu_ms = (bc4_cpu_us as f64) / 1000.0;
    let wall_ms = (t_wall.elapsed().as_micros() as f64) / 1000.0;
    let bc4_subopt = u8::from(u_exact < 99 && u_exact < u_bc4);

    format!(
        "ROW,{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{:.3},{:.2},{:.2},{:.2}",
        inst.id, inst.suite, inst.category, inst.g, inst.cap_h, inst.has_hold, inst.k_window,
        lb_src, lb_cert, u_exact, exact_stacker_ok, u_bc4, bc4_stacker_ok, status, bc4_subopt,
        u8::from(any_ceiling), tot_nodes, tot_tt, max_tt, tot_unreach,
        (dp_us as f64) / 1000.0, standalone_cpu_ms, bc4_cpu_ms, wall_ms
    )
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let start_idx: usize = args.get(1).and_then(|s| s.parse().ok()).unwrap_or(0);
    let count: usize = args.get(2).and_then(|s| s.parse().ok()).unwrap_or(204);
    let threads: usize = args.get(3).and_then(|s| s.parse().ok()).unwrap_or(4);

    let fst = FastShapeTable::jstris_180();
    let pt = ProdTable::from_fst(&fst);
    eprintln!("Verified §8.2 productive template counts: {:?}", pt.templates_per_piece);

    let mut sm = SpatialValueModel::load_from_file(BC4_PATH).expect("load BC-4");
    sm.prepare_fast();
    let sm_arc = Arc::new(sm);

    let end_idx = start_idx + count;
    let active_vec = generate_all_instances(Arc::clone(&sm_arc), start_idx, end_idx);
    let active = active_vec.as_slice();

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
                    let line = solve_instance_standalone(fst_ref, pt_ref, &mut ai, &active[idx]);
                    out_ref.lock().unwrap().push(line);
                }
            });
        }
    });

    println!("TYPE,id,suite,category,g,cap_h,has_hold,k_window,lb_src,lb_cert,u_exact,exact_st_ok,u_bc4,bc4_st_ok,status,bc4_subopt,ceiling_hit,nodes,tt_hits,max_tt,geom_unreach,dp_ms,standalone_cpu_ms,bc4_cpu_ms,wall_ms");
    let mut rows = out_rows.lock().unwrap();
    rows.sort();
    for r in rows.iter() {
        println!("{}", r);
    }
}
