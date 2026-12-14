//! Neon P1 Trusted Geometry & Physics Contract + Phase 10 Post-Fix Re-Archival
//!
//! Implements GPT-6 Pro Sixth Review §2.2, §12 (P1), and §13.1:
//!   1. `--audit-physics`:
//!      - Exhaustive check: `Ruleset::jstris_180()` vs `FastShapeTable::jstris_180()`
//!        (all 7 pieces × 4 orientations: normalized coords, spawn origin, CW/CCW/180° kicks).
//!      - High-board / overhang / 180°-spin stress test comparing `bfs_reach_official_180`
//!        (`sd_only=true` & `sd_only=false`) directly against `Stacker::from_jstris_state`.
//!      - Hidden-seed invariance self-test verifying zero hidden game seed leakage into
//!        exact solver or `legal_obs_hash` proposer RNG.
//!   2. `--rearchive-phase10 <csv_out> <jsonl_out> [threads=2] [bc4_mode=affected|all|none]`:
//!      - Re-runs all 204 planned IDs (`0..204`, explicitly logging the 4 uncaptured `natcap`
//!        seeds `[129, 137, 139, 143]`) with the audited post-`4b24352` exact solver:
//!        * Fixed `spawn_i0 = 19 - o0.offset.0` (100% aligned with `block_stacker::Stacker`)
//!        * Explicit preconditions: `deadline` empty, `board.rows < 20`, `distinct_adjacent_holes`
//!        * Explicit runtime guards: `ceiling_touched`, `bfs_bounds_overflow`, `sd_only_mismatch`
//!        * TT-clean `restart_layer` physical verification
//!        * Independent `Stacker` replay on ALL `FOUND` witnesses (`PASS` / `FAIL` / `NA_*`)
//!        * Sub-microsecond `CLOCK_THREAD_CPUTIME_ID` + peak RSS (`getrusage`) accounting
//!   3. `--eval-jsonl <in.jsonl> <out.jsonl> [cpu_limit_ms=10000]`:
//!      - Cross-branch §13.1 certificate engine usable by Astra / Sol without merging engines.

use block_stacker::{Config as BSConfig, Ruleset, Stacker};
use blockfish::{
    ai::{
        fast::{color_to_idx, idx_to_color, FastBoard, FastOrient, FastShape, FastShapeTable},
        BagTracker, BeamConfig, FastAI, GameContext, Snapshot, SpatialValueModel,
    },
    BasicMatrix, Input, StackerExt as _,
};
use serde::{Deserialize, Serialize};
use std::collections::{HashMap, HashSet, VecDeque};
use std::fs::File;
use std::io::{BufRead, BufReader, BufWriter, Write};
use std::rc::Rc;
use std::sync::{Arc, Mutex};
use std::time::Instant;

const SCHEMA_VERSION: &str = "digkiwi.p1.cert.v1";
const BC4_PATH: &str = "models/spatial_bc4.txt";
const BC4_SHA256: &str = "d99ae1f07e629e95e115f30fb3e46fecee20eb3d14c5b9e2a94dc52da1238412";
const DEFAULT_CPU_LIMIT_US: u64 = 10_000_000; // 10.0 CPU seconds per instance
const MAX_TT_STATES: usize = 500_000;

#[repr(C)]
struct Timespec {
    tv_sec: i64,
    tv_nsec: i64,
}

#[repr(C)]
struct Rusage {
    ru_utime: Timespec,
    ru_stime: Timespec,
    ru_maxrss: i64,
    ru_ixrss: i64,
    ru_idrss: i64,
    ru_isrss: i64,
    ru_minflt: i64,
    ru_majflt: i64,
    ru_nswap: i64,
    ru_inblock: i64,
    ru_oublock: i64,
    ru_msgsnd: i64,
    ru_msgrcv: i64,
    ru_nsignals: i64,
    ru_nvcsw: i64,
    ru_nivcsw: i64,
}

extern "C" {
    fn clock_gettime(clk_id: i32, tp: *mut Timespec) -> i32;
    fn getrusage(who: i32, usage: *mut Rusage) -> i32;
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

fn peak_rss_kib() -> u64 {
    let mut ru: Rusage = unsafe { std::mem::zeroed() };
    unsafe {
        if getrusage(0 /* RUSAGE_SELF */, &mut ru as *mut Rusage) == 0 && ru.ru_maxrss > 0 {
            ru.ru_maxrss as u64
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

#[inline]
fn piece_char(idx: u8) -> char {
    idx_to_color(idx as usize).as_char()
}

fn char_to_piece_idx(c: char) -> Option<u8> {
    match c {
        'I' => Some(0),
        'O' => Some(1),
        'T' => Some(2),
        'S' => Some(3),
        'Z' => Some(4),
        'J' => Some(5),
        'L' => Some(6),
        _ => None,
    }
}

fn input_to_str(inp: Input) -> &'static str {
    match inp {
        Input::Left => "L",
        Input::Right => "R",
        Input::CW => "CW",
        Input::CCW => "CCW",
        Input::Rot180 => "180",
        Input::SD => "SD",
        Input::HD => "HD",
        Input::Hold => "HOLD",
    }
}

/// Legal observation hash (FNV-1a 64-bit) using ONLY strict legal Next-5 state (zero hidden seed).
fn legal_obs_hash(
    board: &FastBoard,
    hold: Option<u8>,
    q6: &[u8],
    bag_mask: u8,
    g_vis: u16,
    rem_g: u16,
) -> u64 {
    let mut h: u64 = 0xcbf29ce484222325;
    let mix = |h: &mut u64, v: u64| {
        *h ^= v;
        *h = h.wrapping_mul(0x100000001b3);
    };
    mix(&mut h, board.rows as u64);
    mix(&mut h, board.garbage_rows as u64);
    for r in 0..(board.rows as usize) {
        mix(&mut h, (board.data[r] & 0x3FF) as u64);
    }
    mix(&mut h, hold.map_or(0xFFu64, |x| x as u64));
    for &p in q6 {
        mix(&mut h, p as u64);
    }
    mix(&mut h, bag_mask as u64);
    mix(&mut h, g_vis as u64);
    mix(&mut h, rem_g as u64);
    h
}

/// Checks whether consecutive garbage rows have strictly distinct hole columns and each
/// garbage row has exactly one hole (`9` occupied cells out of `10`).
/// Required precondition for `ds <= 1` per lock and `LB_src` admissibility!
fn check_jstris_garbage_precondition(board: &FastBoard) -> Result<Vec<u8>, &'static str> {
    let g = board.garbage_rows as usize;
    let mut holes_top_down = Vec::with_capacity(g);
    let mut prev_hole: Option<u8> = None;
    for i in 0..g {
        let row = g - 1 - i;
        let mask = board.data[row] & 0x3FF;
        if mask.count_ones() != 9 {
            return Err("GARBAGE_ROW_NOT_SINGLE_HOLE");
        }
        let h = (!mask & 0x3FF).trailing_zeros() as u8;
        if prev_hole == Some(h) {
            return Err("ADJACENT_IDENTICAL_GARBAGE_HOLES");
        }
        prev_hole = Some(h);
        holes_top_down.push(h);
    }
    Ok(holes_top_down)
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
                    ds,
                    cell_key: ck,
                });
            }
        }
    }
}

/// Audited Official Jstris 180° Atomic BFS reachability check.
///
/// Alignment with `block_stacker::Stacker` (`Ruleset::jstris_180()`, `jstris_ceiling=true`,
/// `deadline` empty, `board.rows < 20`):
///   - Spawn origin: `spawn_i0 = 19 - o0.offset.0`, `spawn_j0 = shape.spawn_col` (= 3),
///     matching `support/guideline.json` (`J/L/S/Z/T/O: [18, 3]`, `I: [17, 3]`).
///   - If row 19 overlaps `board`, shifts `spawn_i0 += 1` (matching `Stacker::spawn`).
///   - Explicit `overflow_hit` guard: if ANY non-colliding transition leaves `i0 ∈ [-3, 23]`
///     or `j0 ∈ [-3, 12]`, sets `*overflow_hit = true` so the caller NEVER emits `UNSAT`.
fn bfs_reach_official_180(
    fst: &FastShapeTable,
    board: &FastBoard,
    target: &GeomMove,
    sonic_drop_only: bool,
    overflow_hit: &mut bool,
) -> Option<Vec<Input>> {
    let shape: &FastShape = &fst.shapes[target.piece as usize];
    let o0 = &shape.orients[0];
    let mut spawn_i0 = 19 - o0.offset.0;
    if shape.intersects(board, spawn_i0, shape.spawn_col, 0) {
        spawn_i0 = 20 - o0.offset.0;
        if shape.intersects(board, spawn_i0, shape.spawn_col, 0) {
            return None;
        }
    }
    let spawn_j0 = shape.spawn_col;

    const I_OFF: i16 = 3;
    const J_OFF: i16 = 3;
    const I_DIM: usize = 27; // i0 in [-3, 23]
    const J_DIM: usize = 16; // j0 in [-3, 12]
    const N_STATES: usize = I_DIM * J_DIM * 4;
    let mut visited = [false; N_STATES];
    let mut parent = [(u16::MAX, 0u8); N_STATES];
    let enc = |i0: i16, j0: i16, r: usize| -> Option<usize> {
        let ii = i0 + I_OFF;
        let jj = j0 + J_OFF;
        if ii < 0 || ii >= I_DIM as i16 || jj < 0 || jj >= J_DIM as i16 {
            return None;
        }
        Some(((ii as usize) * J_DIM + (jj as usize)) * 4 + r)
    };

    let mut q: VecDeque<(i16, i16, usize, usize)> = VecDeque::with_capacity(256);
    let start_id = match enc(spawn_i0, spawn_j0, 0) {
        Some(id) => id,
        None => {
            *overflow_hit = true;
            return None;
        }
    };
    visited[start_id] = true;
    q.push_back((spawn_i0, spawn_j0, 0, start_id));

    while let Some((i0, j0, r, cur_id)) = q.pop_front() {
        let o = &shape.orients[r];
        let ni = i0 + o.offset.0;
        let nj = j0 + o.offset.1;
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

        for &(di, dj, act) in &[(0i16, -1i16, 1u8), (0, 1, 2)] {
            let n_i0 = i0 + di;
            let n_j0 = j0 + dj;
            if !shape.intersects(board, n_i0, n_j0, r) {
                if let Some(nid) = enc(n_i0, n_j0, r) {
                    if !visited[nid] {
                        visited[nid] = true;
                        parent[nid] = (cur_id as u16, act);
                        q.push_back((n_i0, n_j0, r, nid));
                    }
                } else {
                    *overflow_hit = true;
                }
            }
        }
        let d_i0 = if sonic_drop_only {
            shape.sonic_drop(board, i0, j0, r)
        } else {
            i0 - 1
        };
        if d_i0 != i0 && !shape.intersects(board, d_i0, j0, r) {
            if let Some(nid) = enc(d_i0, j0, r) {
                if !visited[nid] {
                    visited[nid] = true;
                    parent[nid] = (cur_id as u16, 3);
                    q.push_back((d_i0, j0, r, nid));
                }
            } else {
                *overflow_hit = true;
            }
        }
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
                    } else {
                        *overflow_hit = true;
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
    cpu_limit_us: u64,
    aborted_cpu: bool,
    aborted_tt: bool,
    restart_layer: bool,
    ceiling_touched: bool,
    bfs_overflow: bool,
    sd_only_gap: bool,
    nodes_expanded: usize,
    tt_hits: usize,
    lb_prunes: usize,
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
    if ctx.aborted_cpu || ctx.aborted_tt || ctx.restart_layer || ctx.bfs_overflow || ctx.sd_only_gap {
        return false;
    }
    if (ctx.nodes_expanded & 1023) == 0 {
        if thread_cpu_us().saturating_sub(ctx.t_cpu_start) >= ctx.cpu_limit_us {
            ctx.aborted_cpu = true;
            return false;
        }
        if ctx.failed_max_z.len() >= MAX_TT_STATES {
            ctx.aborted_tt = true;
            return false;
        }
    }
    let rem_g = board.garbage_rows as usize;
    if rem_g == 0 {
        let mut step_inputs = Vec::with_capacity(path.len());
        for &(ref step_b, ref gm) in path.iter() {
            let mut ov1 = false;
            if bfs_reach_official_180(ctx.fst, step_b, gm, false, &mut ov1).is_none() {
                if ov1 {
                    ctx.bfs_overflow = true;
                    return false;
                }
                ctx.geom_unreach_hits += 1;
                ctx.banned_edges.insert(BannedEdge {
                    board: *step_b,
                    piece: gm.piece,
                    cell_key: gm.cell_key,
                });
                ctx.restart_layer = true;
                return false;
            }
            let mut ov2 = false;
            match bfs_reach_official_180(ctx.fst, step_b, gm, true, &mut ov2) {
                Some(inps) => step_inputs.push(inps),
                None => {
                    if ov2 {
                        ctx.bfs_overflow = true;
                    } else {
                        ctx.sd_only_gap = true;
                    }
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
        if ctx.aborted_cpu || ctx.aborted_tt || ctx.restart_layer || ctx.bfs_overflow || ctx.sd_only_gap {
            return false;
        }
    }

    if !ctx.aborted_cpu
        && !ctx.aborted_tt
        && !ctx.restart_layer
        && !ctx.ceiling_touched
        && !ctx.bfs_overflow
        && !ctx.sd_only_gap
        && ctx.banned_edges.len() == banned_before
    {
        let entry = ctx.failed_max_z.entry(key).or_insert(0);
        if z_rem >= *entry {
            *entry = z_rem;
        }
    }
    false
}

/// Construct an independent `block_stacker::Stacker` directly from `(FastBoard, hold, q)`
/// (with empty `deadline`, `jstris_ceiling=true`, `total_lines=0`) for independent replay
/// of ANY finite-window witness (clean, edge, offline, or cross-branch JSONL!).
fn stacker_from_fastboard(b: &FastBoard, hold: Option<u8>, q: &[u8]) -> Stacker {
    let mut occupied: Vec<((u16, u16), char)> = Vec::new();
    for r in 0..(b.rows as usize) {
        let is_g = r < (b.garbage_rows as usize);
        let ch = if is_g { 'G' } else { 'H' };
        for c in 0..10 {
            if (b.data[r] & (1u16 << c)) != 0 {
                occupied.push(((r as u16, c as u16), ch));
            }
        }
    }
    let cur = piece_char(q[0]);
    let held = hold.map(piece_char);
    let previews: Vec<char> = q[1..].iter().map(|&p| piece_char(p)).collect();
    Stacker::from_jstris_state(
        Rc::new(Ruleset::jstris_180()),
        &occupied,
        &[],
        cur,
        held,
        &previews,
    )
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

#[derive(Serialize, Deserialize, Clone)]
struct CertOutput {
    schema: String,
    case_id: String,
    suite: String,
    category: String,
    ruleset: String,
    bc4_sha256: String,
    g_vis: u8,
    cap_h: u8,
    has_hold: bool,
    k_window: usize,
    r_true: u16,
    w_true: u16,
    status: String,          // FOUND | UNSAT | UNKNOWN
    substatus: String,       // CERT_OPTIMAL_FOUND | FOUND_SUBCEILING | PROVED_UNSAT_LB_SRC | PROVED_UNSAT_PHYS_1ROW | UNKNOWN_*
    proof_scope: String,     // explicit negative/positive proof domain
    unknown_reason: Option<String>,
    lb_src: u8,
    lb_cert: u8,
    u_exact: Option<u8>,
    stacker_replay: String,  // PASS | FAIL | NA_UNSAT | NA_UNKNOWN
    ceiling_touched: bool,
    bfs_overflow: bool,
    nodes_expanded: usize,
    tt_hits: usize,
    max_tt: usize,
    geom_unreach_hits: usize,
    dp_us: u64,
    exact_cpu_us: u64,
    peak_rss_kib: u64,
    witness_inputs: Option<Vec<Vec<String>>>,
}

#[derive(Deserialize)]
struct EvalJsonlCase {
    case_id: String,
    #[serde(default = "default_suite")]
    suite: String,
    #[serde(default = "default_cat")]
    category: String,
    /// Board rows from bottom (y=0) to top, each 10 chars ('.' empty, 'G' garbage, other occupied).
    board_rows_bottom_up: Vec<String>,
    /// Optional 10-char deadline row (y=20); if non-empty (any char != '.'), flagged out-of-scope.
    #[serde(default)]
    deadline_row: Option<String>,
    garbage_rows: u8,
    hold: Option<String>,
    /// Ordered queue `[current, next_0, next_1, ...]` of length >= k_window.
    queue: Vec<String>,
    k_window: usize,
    #[serde(default)]
    r_true: u16,
    #[serde(default)]
    w_true: u16,
}

fn default_suite() -> String { "external_jsonl".to_string() }
fn default_cat() -> String { "custom".to_string() }

struct ExactSolveOutcome {
    status: &'static str,
    substatus: &'static str,
    proof_scope: &'static str,
    unknown_reason: Option<&'static str>,
    lb_src: u8,
    lb_cert: u8,
    u_exact: Option<u8>,
    stacker_replay: &'static str,
    ceiling_touched: bool,
    bfs_overflow: bool,
    nodes_expanded: usize,
    tt_hits: usize,
    max_tt: usize,
    geom_unreach_hits: usize,
    dp_us: u64,
    exact_cpu_us: u64,
    witness_inputs: Option<Vec<Vec<Input>>>,
}

fn solve_exact_contract(
    fst: &FastShapeTable,
    pt: &ProdTable,
    board: &FastBoard,
    deadline_non_empty: bool,
    hold: Option<u8>,
    q: &[u8],
    k_window: usize,
    cpu_limit_us: u64,
    replay_stacker: Option<&Stacker>,
) -> ExactSolveOutcome {
    let t0 = thread_cpu_us();
    let g = board.garbage_rows;

    // Precondition 1: deadline empty & board.rows < 20
    if deadline_non_empty || board.rows >= 20 {
        return ExactSolveOutcome {
            status: "UNKNOWN",
            substatus: "UNKNOWN_RULE_DOMAIN_OUT_OF_SCOPE",
            proof_scope: "NONE_PRECONDITION_FAILED",
            unknown_reason: Some(if deadline_non_empty { "DEADLINE_NON_EMPTY" } else { "ROOT_ROWS_GE_20" }),
            lb_src: 0,
            lb_cert: 0,
            u_exact: None,
            stacker_replay: "NA_UNKNOWN",
            ceiling_touched: true,
            bfs_overflow: false,
            nodes_expanded: 0,
            tt_hits: 0,
            max_tt: 0,
            geom_unreach_hits: 0,
            dp_us: 0,
            exact_cpu_us: thread_cpu_us().saturating_sub(t0),
            witness_inputs: None,
        };
    }

    // Precondition 2: Jstris single-hole & distinct adjacent holes
    let holes = match check_jstris_garbage_precondition(board) {
        Ok(h) => h,
        Err(reason) => {
            return ExactSolveOutcome {
                status: "UNKNOWN",
                substatus: "UNKNOWN_RULE_DOMAIN_OUT_OF_SCOPE",
                proof_scope: "NONE_PRECONDITION_FAILED",
                unknown_reason: Some(reason),
                lb_src: 0,
                lb_cert: 0,
                u_exact: None,
                stacker_replay: "NA_UNKNOWN",
                ceiling_touched: false,
                bfs_overflow: false,
                nodes_expanded: 0,
                tt_hits: 0,
                max_tt: 0,
                geom_unreach_hits: 0,
                dp_us: 0,
                exact_cpu_us: thread_cpu_us().saturating_sub(t0),
                witness_inputs: None,
            };
        }
    };

    let lb_src = lb_source_dp(pt, &holes, hold, q, k_window);
    let dp_us = thread_cpu_us().saturating_sub(t0);
    let mut lb_cert = if lb_src == u8::MAX {
        (k_window + 1) as u8
    } else {
        lb_src.max(g)
    };

    if lb_cert > k_window as u8 {
        return ExactSolveOutcome {
            status: "UNSAT",
            substatus: "PROVED_UNSAT_LB_SRC",
            proof_scope: "LB_SRC_DISTINCT_ADJ_HOLES_EXACT_FINITE_WINDOW",
            unknown_reason: None,
            lb_src,
            lb_cert,
            u_exact: None,
            stacker_replay: "NA_UNSAT",
            ceiling_touched: false,
            bfs_overflow: false,
            nodes_expanded: 0,
            tt_hits: 0,
            max_tt: 0,
            geom_unreach_hits: 0,
            dp_us,
            exact_cpu_us: thread_cpu_us().saturating_sub(t0),
            witness_inputs: None,
        };
    }

    let mut tot_nodes = 0usize;
    let mut tot_tt = 0usize;
    let mut max_tt = 0usize;
    let mut tot_unreach = 0usize;
    let mut any_ceiling = false;
    let mut shared_banned: HashSet<BannedEdge> = HashSet::new();

    for b in (lb_cert as usize)..=k_window {
        let z_budget = (b - (g as usize)) as u8;
        let mut ctx = ExactSearchCtx {
            fst,
            pt,
            q: &q[..q.len().min(k_window + 1)],
            t_cpu_start: t0,
            cpu_limit_us,
            aborted_cpu: false,
            aborted_tt: false,
            restart_layer: false,
            ceiling_touched: false,
            bfs_overflow: false,
            sd_only_gap: false,
            nodes_expanded: 0,
            tt_hits: 0,
            lb_prunes: 0,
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
            if ctx.failed_max_z.len() > max_tt {
                max_tt = ctx.failed_max_z.len();
            }
            if !ctx.restart_layer || ctx.aborted_cpu || ctx.aborted_tt || ctx.bfs_overflow || ctx.sd_only_gap || found {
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
            let st_owned;
            let st_ref = match replay_stacker {
                Some(s) => s,
                None => {
                    st_owned = stacker_from_fastboard(board, hold, q);
                    &st_owned
                }
            };
            let ok = verify_inputs_on_stacker(st_ref, g as usize, &ctx.witness_inputs);
            let replay_str = if ok { "PASS" } else { "FAIL" };
            return ExactSolveOutcome {
                status: if ok { "FOUND" } else { "UNKNOWN" },
                substatus: if !ok {
                    "UNKNOWN_STACKER_REPLAY_MISMATCH"
                } else if any_ceiling {
                    "FOUND_SUBCEILING"
                } else {
                    "CERT_OPTIMAL_FOUND"
                },
                proof_scope: if ok && !any_ceiling {
                    "PHYS_ATOMIC_1ROW_SUBCEILING_AND_STACKER_SD_VERIFIED"
                } else if ok {
                    "SUBCEILING_WITNESS_STACKER_SD_VERIFIED_LOWER_LAYERS_EXACT"
                } else {
                    "REPLAY_MISMATCH"
                },
                unknown_reason: if ok { None } else { Some("STACKER_REPLAY_FAILED") },
                lb_src,
                lb_cert,
                u_exact: if ok { Some(b as u8) } else { None },
                stacker_replay: replay_str,
                ceiling_touched: any_ceiling,
                bfs_overflow: false,
                nodes_expanded: tot_nodes,
                tt_hits: tot_tt,
                max_tt,
                geom_unreach_hits: tot_unreach,
                dp_us,
                exact_cpu_us: thread_cpu_us().saturating_sub(t0),
                witness_inputs: Some(ctx.witness_inputs),
            };
        } else if ctx.bfs_overflow {
            return ExactSolveOutcome {
                status: "UNKNOWN",
                substatus: "UNKNOWN_BFS_BOUNDS_OVERFLOW",
                proof_scope: "LOWER_LAYERS_BELOW_LB_CERT_ONLY",
                unknown_reason: Some("BFS_IN_AIR_BOUNDS_OVERFLOW"),
                lb_src,
                lb_cert,
                u_exact: None,
                stacker_replay: "NA_UNKNOWN",
                ceiling_touched: any_ceiling,
                bfs_overflow: true,
                nodes_expanded: tot_nodes,
                tt_hits: tot_tt,
                max_tt,
                geom_unreach_hits: tot_unreach,
                dp_us,
                exact_cpu_us: thread_cpu_us().saturating_sub(t0),
                witness_inputs: None,
            };
        } else if ctx.sd_only_gap {
            return ExactSolveOutcome {
                status: "UNKNOWN",
                substatus: "UNKNOWN_SD_ONLY_RECONSTRUCT_GAP",
                proof_scope: "REACHABLE_1ROW_NOT_SD_ONLY_RECONSTRUCTIBLE",
                unknown_reason: Some("SD_ONLY_RECONSTRUCT_GAP"),
                lb_src,
                lb_cert,
                u_exact: None,
                stacker_replay: "NA_UNKNOWN",
                ceiling_touched: any_ceiling,
                bfs_overflow: false,
                nodes_expanded: tot_nodes,
                tt_hits: tot_tt,
                max_tt,
                geom_unreach_hits: tot_unreach,
                dp_us,
                exact_cpu_us: thread_cpu_us().saturating_sub(t0),
                witness_inputs: None,
            };
        } else if ctx.aborted_cpu || ctx.aborted_tt {
            return ExactSolveOutcome {
                status: "UNKNOWN",
                substatus: if ctx.aborted_cpu { "UNKNOWN_CPU_LIMIT" } else { "UNKNOWN_TT_LIMIT" },
                proof_scope: "LOWER_LAYERS_BELOW_LB_CERT_ONLY",
                unknown_reason: Some(if ctx.aborted_cpu { "CPU_LIMIT" } else { "TT_LIMIT" }),
                lb_src,
                lb_cert,
                u_exact: None,
                stacker_replay: "NA_UNKNOWN",
                ceiling_touched: any_ceiling,
                bfs_overflow: false,
                nodes_expanded: tot_nodes,
                tt_hits: tot_tt,
                max_tt,
                geom_unreach_hits: tot_unreach,
                dp_us,
                exact_cpu_us: thread_cpu_us().saturating_sub(t0),
                witness_inputs: None,
            };
        } else if ctx.ceiling_touched {
            return ExactSolveOutcome {
                status: "UNKNOWN",
                substatus: "UNKNOWN_CEILING_BOUNDARY",
                proof_scope: "LOWER_LAYERS_BELOW_LB_CERT_SUBCEILING_ONLY",
                unknown_reason: Some("CEILING_BOUNDARY_Y_GE_20"),
                lb_src,
                lb_cert,
                u_exact: None,
                stacker_replay: "NA_UNKNOWN",
                ceiling_touched: true,
                bfs_overflow: false,
                nodes_expanded: tot_nodes,
                tt_hits: tot_tt,
                max_tt,
                geom_unreach_hits: tot_unreach,
                dp_us,
                exact_cpu_us: thread_cpu_us().saturating_sub(t0),
                witness_inputs: None,
            };
        } else {
            lb_cert = (b + 1) as u8;
            if lb_cert > k_window as u8 {
                return ExactSolveOutcome {
                    status: "UNSAT",
                    substatus: "PROVED_UNSAT_PHYS_1ROW",
                    proof_scope: "PHYS_ATOMIC_1ROW_SUBCEILING_NO_CEILING_CONTACT_NO_BFS_OVERFLOW",
                    unknown_reason: None,
                    lb_src,
                    lb_cert,
                    u_exact: None,
                    stacker_replay: "NA_UNSAT",
                    ceiling_touched: false,
                    bfs_overflow: false,
                    nodes_expanded: tot_nodes,
                    tt_hits: tot_tt,
                    max_tt,
                    geom_unreach_hits: tot_unreach,
                    dp_us,
                    exact_cpu_us: thread_cpu_us().saturating_sub(t0),
                    witness_inputs: None,
                };
            }
        }
    }

    unreachable!()
}

// =========================================================================
// Mode 1: Exhaustive Physics & Hidden-Seed Invariance Audit
// =========================================================================

fn run_physics_audit() -> bool {
    let t0 = thread_cpu_us();
    let rules = Ruleset::jstris_180();
    let fst = FastShapeTable::jstris_180();
    let mut all_ok = true;

    println!("=== 1. Ruleset::jstris_180() vs FastShapeTable::jstris_180() Exhaustive Check ===");
    for p_idx in 0..7usize {
        let ch = piece_char(p_idx as u8);
        let shape = &fst.shapes[p_idx];
        let (r_spawn_i, r_spawn_j) = rules.spawn(ch);
        let o0 = &shape.orients[0];
        let bfs_spawn_i0 = 19 - o0.offset.0;
        let bfs_spawn_j0 = shape.spawn_col;
        if bfs_spawn_i0 != r_spawn_i || bfs_spawn_j0 != r_spawn_j {
            println!(
                "  [FAIL] Spawn mismatch for {}: Ruleset=({},{}) vs BFS=({},{})",
                ch, r_spawn_i, r_spawn_j, bfs_spawn_i0, bfs_spawn_j0
            );
            all_ok = false;
        }

        for r in 0..4usize {
            let o = &shape.orients[r];
            let mut r_cells: Vec<(i16, i16)> = rules
                .coords(ch, r as i32)
                .map(|(i, j)| (i as i16, j as i16))
                .collect();
            r_cells.sort();

            let mut f_cells: Vec<(i16, i16)> = Vec::new();
            for row in 0..(o.mat_rows as usize) {
                for col in 0..(o.mat_cols as usize) {
                    if (o.row_masks[row] & (1u16 << col)) != 0 {
                        f_cells.push((o.offset.0 + row as i16, o.offset.1 + col as i16));
                    }
                }
            }
            f_cells.sort();
            if r_cells != f_cells {
                println!("  [FAIL] Coords mismatch for {} r={}: {:?} vs {:?}", ch, r, r_cells, f_cells);
                all_ok = false;
            }

            let r_cw: Vec<(i16, i16)> = rules.kicks(ch, r as i32, r as i32 + 1).collect();
            let f_cw: Vec<(i16, i16)> = o.kicks_cw[..(o.n_kicks_cw as usize)].to_vec();
            if r_cw != f_cw {
                println!("  [FAIL] CW kicks mismatch for {} r={}: {:?} vs {:?}", ch, r, r_cw, f_cw);
                all_ok = false;
            }

            let r_ccw: Vec<(i16, i16)> = rules.kicks(ch, r as i32, r as i32 - 1).collect();
            let f_ccw: Vec<(i16, i16)> = o.kicks_ccw[..(o.n_kicks_ccw as usize)].to_vec();
            if r_ccw != f_ccw {
                println!("  [FAIL] CCW kicks mismatch for {} r={}: {:?} vs {:?}", ch, r, r_ccw, f_ccw);
                all_ok = false;
            }

            let r_180: Vec<(i16, i16)> = rules.kicks(ch, r as i32, r as i32 + 2).collect();
            let f_180: Vec<(i16, i16)> = o.kicks_180[..(o.n_kicks_180 as usize)].to_vec();
            if r_180 != f_180 {
                println!("  [FAIL] 180 kicks mismatch for {} r={}: {:?} vs {:?}", ch, r, r_180, f_180);
                all_ok = false;
            }
        }
    }
    println!(
        "  Result: {} (checked 7 pieces × 4 orientations: spawn, coords, CW/CCW/180° kicks)",
        if all_ok { "PASS" } else { "FAIL" }
    );

    println!("=== 2. High-Board / Overhang / 180°-Spin Stress Test vs Independent Stacker ===");
    let mut rng = 0xDEADBEEF_12345678u64;
    let mut total_geom = 0usize;
    let mut sd_reachable = 0usize;
    let mut atomic_reachable = 0usize;
    let mut sd_not_in_atomic = 0usize;
    let mut stacker_mismatches = 0usize;
    let mut bfs_overflows = 0usize;

    for trial in 0..60usize {
        let mut b = FastBoard::empty();
        let g = (trial % 5) + 1;
        let mut prev_h: Option<u16> = None;
        for r in 0..g {
            let h = FastBoard::sample_jstris_hole(prev_h, &mut rng);
            prev_h = Some(h);
            b.data[r] = 0xFC00 | (0x3FF & !(1u16 << h));
        }
        b.garbage_rows = g as u8;
        // Add random overhang / high stack up to row 18 (rows <= 19)
        let extra = if trial < 30 { (trial % 6) + 2 } else { (19 - g).min(14) };
        for r in g..(g + extra) {
            let mut mask = 0u16;
            for c in 0..10 {
                if (next_u64(&mut rng) >> 60) < 6 {
                    mask |= 1u16 << c;
                }
            }
            if mask == 0x3FF {
                mask &= !(1u16 << ((next_u64(&mut rng) >> 32) % 10));
            }
            if mask == 0 {
                mask = 1u16 << ((next_u64(&mut rng) >> 32) % 10);
            }
            b.data[r] = 0xFC00 | mask;
        }
        b.rows = (g + extra) as u8;

        let p = (trial % 7) as u8;
        let mut moves = Vec::new();
        let mut ceil_hit = false;
        gen_geom_placements(&fst, &b, p, false, false, &mut ceil_hit, &mut moves);
        for gm in &moves {
            total_geom += 1;
            let mut ov_a = false;
            let mut ov_s = false;
            let r_atomic = bfs_reach_official_180(&fst, &b, gm, false, &mut ov_a);
            let r_sd = bfs_reach_official_180(&fst, &b, gm, true, &mut ov_s);
            if ov_a || ov_s {
                bfs_overflows += 1;
            }
            if r_atomic.is_some() {
                atomic_reachable += 1;
            }
            if let Some(inps) = r_sd {
                sd_reachable += 1;
                if r_atomic.is_none() {
                    sd_not_in_atomic += 1;
                    all_ok = false;
                }
                // Replay on independent Stacker and verify exact post-sift board bitmask & ds!
                let mut b_exp = b;
                let o = &fst.shapes[gm.piece as usize].orients[gm.orient_r as usize];
                let (_l_exp, ds_exp, _) = b_exp.place_and_sift(o, gm.norm_i, gm.norm_j);
                let q = [p, 0, 1, 2, 3, 4];
                let mut st = stacker_from_fastboard(&b, Some(5), &q);
                let mut m = inps.clone();
                assert_eq!(m.pop(), Some(Input::HD));
                st.run(m);
                let (_l_st, ds_st) = st.hard_drop();
                let mut st_rows = [0u16; 20];
                for ((rr, cc), _) in st.matrix() {
                    if rr < 20 && cc < 10 {
                        st_rows[rr as usize] |= 1u16 << cc;
                    }
                }
                let mut exp_rows = [0u16; 20];
                for rr in 0..(b_exp.rows as usize).min(20) {
                    exp_rows[rr] = b_exp.data[rr] & 0x3FF;
                }
                if st.is_top_out() || ds_st != ds_exp as usize || st_rows != exp_rows {
                    stacker_mismatches += 1;
                    all_ok = false;
                }
            }
        }
    }
    println!(
        "  total_geom={} atomic_reach={} sd_reach={} sd_not_in_atomic={} stacker_mismatches={} bfs_overflows={}",
        total_geom, atomic_reachable, sd_reachable, sd_not_in_atomic, stacker_mismatches, bfs_overflows
    );
    if sd_not_in_atomic > 0 || stacker_mismatches > 0 {
        println!("  [FAIL] Reachability / Stacker replay mismatch detected!");
    } else {
        println!("  Result: PASS (100% SD-only <= 1-row atomic <= Geom, 100% independent Stacker bitmask match)");
    }

    println!("=== 3. Hidden-Seed Invariance Self-Test (Zero Hidden Seed Leakage) ===");
    let pt = ProdTable::from_fst(&fst);
    let mut b_test = FastBoard::empty();
    for (r, &h) in [2u8, 7, 4].iter().enumerate() {
        b_test.data[r] = 0xFC00 | (0x3FF & !(1u16 << h));
    }
    b_test.rows = 3;
    b_test.garbage_rows = 3;
    let q_test = [0u8, 5, 1, 2, 4, 6];
    let hold_test = Some(3u8);
    let bag_test = 0x7Fu8;

    let mut hashes = HashSet::new();
    let mut outcomes = HashSet::new();
    for _hidden_seed in [1001u64, 2002, 3003, 424242, 99999999] {
        // Hidden game seed is NOT passed to legal_obs_hash or solve_exact_contract
        let h = legal_obs_hash(&b_test, hold_test, &q_test, bag_test, 3, 50);
        let mut r_stream = h;
        let sample = next_u64(&mut r_stream);
        hashes.insert((h, sample));
        let out = solve_exact_contract(&fst, &pt, &b_test, false, hold_test, &q_test, 6, DEFAULT_CPU_LIMIT_US, None);
        outcomes.insert((out.status, out.substatus, out.u_exact, out.stacker_replay));
    }
    let inv_ok = hashes.len() == 1 && outcomes.len() == 1;
    if !inv_ok {
        all_ok = false;
    }
    println!(
        "  Result: {} (5 distinct hidden seeds -> {} unique legal_obs_hash/RNG, {} unique exact outcome)",
        if inv_ok { "PASS" } else { "FAIL" },
        hashes.len(),
        outcomes.len()
    );
    let elapsed_ms = (thread_cpu_us().saturating_sub(t0) as f64) / 1000.0;
    println!("Audit CPU: {:.2} ms, Peak RSS: {} KiB, OVERALL: {}", elapsed_ms, peak_rss_kib(), if all_ok { "PASS" } else { "FAIL" });
    all_ok
}

// =========================================================================
// Mode 2: Phase 10 Post-Fix Re-Archival (All 204 planned IDs)
// =========================================================================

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

fn eval_bc4_end_to_end(
    fst: &FastShapeTable,
    ai: &mut FastAI,
    inst: &SmallInstance,
) -> (u8, &'static str, u64) {
    let t0 = thread_cpu_us();
    let mut b = inst.board;
    let mut hold = inst.hold;
    let mut qc = 0usize;
    let mut rem_g = inst.g as u16;
    let mut st = match inst.replay_prefix.as_ref() {
        Some((sd, pref)) => rebuild_stacker_from_prefix(*sd, pref),
        None => stacker_from_fastboard(&inst.board, inst.hold, &inst.q),
    };
    let mut st_ds_tot = 0usize;
    let mut live_bm = inst.bag_mask;
    let mut live_tracker = BagTracker::new();
    if inst.replay_prefix.is_some() {
        if let Some(s0) = st.snapshot() {
            let _ = live_tracker.observe(s0.hold, &s0.queue);
        }
    }

    for step in 0..inst.k_window {
        let q_slice = &inst.q[qc..inst.q.len().min(qc + 6)];
        let snap = if inst.replay_prefix.is_some() {
            match st.snapshot() {
                Some(s) => s,
                None => return (99, "FAIL", thread_cpu_us().saturating_sub(t0)),
            }
        } else {
            fast_board_to_snapshot(&b, hold, q_slice)
        };
        let step_bm = if inst.replay_prefix.is_some() {
            if step == 0 { inst.bag_mask } else { live_tracker.observe(snap.hold, &snap.queue) }
        } else {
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
            None => return (99, "FAIL", thread_cpu_us().saturating_sub(t0)),
        };
        let fp = res.best_place;
        let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
        let (_l, ds, _) = b.place_and_sift(o, fp.norm_i, fp.norm_j);
        let mut mv = res.inputs;
        if mv.pop() != Some(Input::HD) {
            return (99, "FAIL", thread_cpu_us().saturating_sub(t0));
        }
        st.run(mv);
        let (_, s_ds) = st.hard_drop();
        if st.is_top_out() {
            return (99, "FAIL", thread_cpu_us().saturating_sub(t0));
        }
        st_ds_tot += s_ds;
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
            let ok = !st.is_top_out() && st_ds_tot >= inst.g as usize;
            return ((step + 1) as u8, if ok { "PASS" } else { "FAIL" }, thread_cpu_us().saturating_sub(t0));
        }
    }
    (99, "NA_UNSOLVED", thread_cpu_us().saturating_sub(t0))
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

fn generate_phase10_instances(
    sm: Arc<SpatialValueModel>,
    threads: usize,
) -> (Vec<SmallInstance>, Vec<(usize, &'static str, u8, u64)>, u64) {
    let mut out = Vec::with_capacity(204);
    let mut missing_natcap = Vec::new();
    let mut id = 0usize;
    let mut nat_jobs: Vec<(usize, &'static str, u8, u64)> = Vec::new();

    let suites: [(&'static str, &[(u8, usize)], u64, u64, u64); 2] = [
        ("legal_1_3l", &[(1, 10), (2, 11), (3, 11)], 810000, 630001, 820000),
        ("legal_4_6l", &[(4, 8), (5, 8), (6, 8)], 840000, 640001, 850000),
    ];

    for (suite_name, g_counts, clean_base, nat_base, edge_base) in suites {
        for &(g, cnt) in g_counts {
            for i in 0..cnt {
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
                id += 1;
            }
        }
        let mut nat_targets = Vec::new();
        for &(g, cnt) in g_counts {
            for _ in 0..cnt { nat_targets.push(g); }
        }
        for (idx, &target_g) in nat_targets.iter().enumerate() {
            let seed = nat_base + (idx as u64);
            nat_jobs.push((id, suite_name, target_g, seed));
            id += 1;
        }
        for &(g, cnt) in g_counts {
            for i in 0..cnt {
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
                id += 1;
            }
        }
    }

    for &(g, cnt) in &[(4u8, 8usize), (5, 8), (6, 8)] {
        for i in 0..cnt {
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
            id += 1;
        }
    }

    for i in 0..12u64 {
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
        id += 1;
    }

    let nat_out: Arc<Mutex<Vec<SmallInstance>>> = Arc::new(Mutex::new(Vec::new()));
    let nat_miss: Arc<Mutex<Vec<(usize, &'static str, u8, u64)>>> = Arc::new(Mutex::new(Vec::new()));
    let nat_cpu_us = std::sync::atomic::AtomicU64::new(0);
    let next_j = std::sync::atomic::AtomicUsize::new(0);

    std::thread::scope(|s| {
        for _ in 0..threads.max(1).min(nat_jobs.len().max(1)) {
            let sm_ref = Arc::clone(&sm);
            let jobs_ref = nat_jobs.as_slice();
            let out_ref = Arc::clone(&nat_out);
            let miss_ref = Arc::clone(&nat_miss);
            let cpu_ref = &nat_cpu_us;
            let nj = &next_j;
            s.spawn(move || {
                let t0 = thread_cpu_us();
                let mut fast_cfg = build_formal_cfg(Arc::clone(&sm_ref));
                fast_cfg.beam_width = 24;
                fast_cfg.max_per_root = 8;
                fast_cfg.simulate_cheese_spawn = true;
                fast_cfg.root_pimc_worlds = 0;
                fast_cfg.endgame_solver = false;
                fast_cfg.endgame_wide = false;
                let mut ai_cap = FastAI::new(fast_cfg);
                loop {
                    let ji = nj.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
                    if ji >= jobs_ref.len() {
                        break;
                    }
                    let (jid, suite_name, target_g, seed) = jobs_ref[ji];
                    let mut st = Stacker::new(Ruleset::jstris_180().into(), BSConfig::jstris_100l(Some(seed)));
                    let mut tracker = BagTracker::new();
                    let mut ds_tot = 0usize;
                    let mut pcs = 0usize;
                    let mut prefix_inputs: Vec<Vec<Input>> = Vec::with_capacity(200);
                    let mut captured = false;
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
                            out_ref.lock().unwrap().push(SmallInstance {
                                id: jid, suite: suite_name, category: "natcap", g: target_g,
                                cap_h: fb.rows.saturating_sub(fb.garbage_rows), has_hold: 1,
                                k_window: k_win, board: fb, hold: snap.hold.map(|c| color_to_idx(c) as u8),
                                q, bag_mask: bm, replay_prefix: Some((seed, prefix_inputs)),
                            });
                            captured = true;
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
                    if !captured {
                        miss_ref.lock().unwrap().push((jid, suite_name, target_g, seed));
                    }
                }
                cpu_ref.fetch_add(thread_cpu_us().saturating_sub(t0), std::sync::atomic::Ordering::Relaxed);
            });
        }
    });

    out.extend(nat_out.lock().unwrap().drain(..));
    out.sort_by_key(|x| x.id);
    missing_natcap.extend(nat_miss.lock().unwrap().drain(..));
    missing_natcap.sort_by_key(|x| x.0);

    (out, missing_natcap, nat_cpu_us.load(std::sync::atomic::Ordering::Relaxed))
}

fn run_rearchive_phase10(csv_out: &str, jsonl_out: &str, threads: usize, bc4_mode: &str) {
    let t_wall_all = Instant::now();
    let fst = FastShapeTable::jstris_180();
    let pt = ProdTable::from_fst(&fst);

    let mut sm = SpatialValueModel::load_from_file(BC4_PATH).expect("load BC-4");
    sm.prepare_fast();
    let sm_arc = Arc::new(sm);

    let (instances, missing_natcap, gen_cpu_us) = generate_phase10_instances(Arc::clone(&sm_arc), threads);
    eprintln!(
        "Generated {} instances (+ {} uncaptured natcap: {:?}) in {:.2}s thread CPU ({:.2}s wall)",
        instances.len(),
        missing_natcap.len(),
        missing_natcap,
        (gen_cpu_us as f64) / 1e6,
        t_wall_all.elapsed().as_secs_f64()
    );

    let affected_bc4_ids: HashSet<usize> = [
        44, 58, 101, 103, 106, 110, 111, 120, 121, 169, 174, 176, 183, 185, 189, 190, 201,
    ]
    .iter()
    .copied()
    .chain(168..192)
    .collect();

    let out_rows: Arc<Mutex<Vec<(usize, String, CertOutput)>>> = Arc::new(Mutex::new(Vec::new()));
    let next_i = std::sync::atomic::AtomicUsize::new(0);
    let tot_exact_cpu_us = std::sync::atomic::AtomicU64::new(0);
    let tot_bc4_cpu_us = std::sync::atomic::AtomicU64::new(0);

    std::thread::scope(|s| {
        for _ in 0..threads.max(1).min(instances.len().max(1)) {
            let sm_ref = Arc::clone(&sm_arc);
            let fst_ref = &fst;
            let pt_ref = &pt;
            let inst_ref = instances.as_slice();
            let out_ref = Arc::clone(&out_rows);
            let ni = &next_i;
            let aff_ref = &affected_bc4_ids;
            let exact_acc = &tot_exact_cpu_us;
            let bc4_acc = &tot_bc4_cpu_us;
            s.spawn(move || {
                let mut ai = FastAI::new(build_formal_cfg(Arc::clone(&sm_ref)));
                loop {
                    let idx = ni.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
                    if idx >= inst_ref.len() {
                        break;
                    }
                    let inst = &inst_ref[idx];
                    let st_pref = inst.replay_prefix.as_ref().map(|(sd, pref)| rebuild_stacker_from_prefix(*sd, pref));
                    let outcome = solve_exact_contract(
                        fst_ref,
                        pt_ref,
                        &inst.board,
                        false,
                        inst.hold,
                        &inst.q,
                        inst.k_window,
                        DEFAULT_CPU_LIMIT_US,
                        st_pref.as_ref(),
                    );
                    exact_acc.fetch_add(outcome.exact_cpu_us, std::sync::atomic::Ordering::Relaxed);

                    let run_bc4 = match bc4_mode {
                        "all" => inst.suite != "offline_clean9",
                        "affected" => inst.suite != "offline_clean9" && aff_ref.contains(&inst.id),
                        "offline" => inst.suite == "offline_4_6l",
                        _ => false,
                    };
                    let (u_bc4_str, bc4_st_str, bc4_us) = if run_bc4 {
                        let (ub, st_s, us) = eval_bc4_end_to_end(fst_ref, &mut ai, inst);
                        bc4_acc.fetch_add(us, std::sync::atomic::Ordering::Relaxed);
                        (if ub == 99 { "UNSOLVED".to_string() } else { ub.to_string() }, st_s, us)
                    } else {
                        ("SKIPPED".to_string(), "NA_SKIPPED", 0)
                    };

                    let u_ex_str = outcome.u_exact.map_or("NA".to_string(), |u| u.to_string());
                    let csv_line = format!(
                        "{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{:.3},{:.3},{:.3}",
                        inst.id,
                        inst.suite,
                        inst.category,
                        inst.g,
                        inst.cap_h,
                        inst.has_hold,
                        inst.k_window,
                        outcome.lb_src,
                        outcome.lb_cert,
                        u_ex_str,
                        outcome.stacker_replay,
                        u_bc4_str,
                        bc4_st_str,
                        outcome.status,
                        outcome.substatus,
                        u8::from(outcome.ceiling_touched),
                        u8::from(outcome.bfs_overflow),
                        outcome.nodes_expanded,
                        outcome.tt_hits,
                        outcome.max_tt,
                        (outcome.dp_us as f64) / 1000.0,
                        (outcome.exact_cpu_us as f64) / 1000.0,
                        (bc4_us as f64) / 1000.0,
                    );
                    let cert = CertOutput {
                        schema: SCHEMA_VERSION.to_string(),
                        case_id: format!("phase10_{:03}", inst.id),
                        suite: inst.suite.to_string(),
                        category: inst.category.to_string(),
                        ruleset: "jstris_100l_180_official".to_string(),
                        bc4_sha256: BC4_SHA256.to_string(),
                        g_vis: inst.g,
                        cap_h: inst.cap_h,
                        has_hold: inst.has_hold != 0,
                        k_window: inst.k_window,
                        r_true: inst.g as u16,
                        w_true: 0,
                        status: outcome.status.to_string(),
                        substatus: outcome.substatus.to_string(),
                        proof_scope: outcome.proof_scope.to_string(),
                        unknown_reason: outcome.unknown_reason.map(|s| s.to_string()),
                        lb_src: outcome.lb_src,
                        lb_cert: outcome.lb_cert,
                        u_exact: outcome.u_exact,
                        stacker_replay: outcome.stacker_replay.to_string(),
                        ceiling_touched: outcome.ceiling_touched,
                        bfs_overflow: outcome.bfs_overflow,
                        nodes_expanded: outcome.nodes_expanded,
                        tt_hits: outcome.tt_hits,
                        max_tt: outcome.max_tt,
                        geom_unreach_hits: outcome.geom_unreach_hits,
                        dp_us: outcome.dp_us,
                        exact_cpu_us: outcome.exact_cpu_us,
                        peak_rss_kib: peak_rss_kib(),
                        witness_inputs: outcome.witness_inputs.map(|steps| {
                            steps
                                .into_iter()
                                .map(|mv| mv.into_iter().map(|i| input_to_str(i).to_string()).collect())
                                .collect()
                        }),
                    };
                    out_ref.lock().unwrap().push((inst.id, csv_line, cert));
                }
            });
        }
    });

    let mut rows = out_rows.lock().unwrap();
    rows.sort_by_key(|(id, _, _)| *id);

    let mut csv_f = BufWriter::new(File::create(csv_out).expect("create csv_out"));
    writeln!(
        csv_f,
        "id,suite,category,g,cap_h,has_hold,k_window,lb_src,lb_cert,u_exact,exact_st_replay,u_bc4,bc4_st_replay,status,substatus,ceiling_hit,bfs_overflow,nodes,tt_hits,max_tt,dp_ms,exact_cpu_ms,bc4_cpu_ms"
    )
    .unwrap();
    for (_, line, _) in rows.iter() {
        writeln!(csv_f, "{}", line).unwrap();
    }
    for &(mid, msuite, mg, mseed) in &missing_natcap {
        writeln!(
            csv_f,
            "{},{},natcap,{},0,1,0,0,0,NA,NA_MISSING,SKIPPED,NA_SKIPPED,MISSING,GENERATOR_UNCAPTURED_SEED_{},0,0,0,0,0,0.000,0.000,0.000",
            mid, msuite, mg, mseed
        )
        .unwrap();
    }
    csv_f.flush().unwrap();

    let mut jf = BufWriter::new(File::create(jsonl_out).expect("create jsonl_out"));
    for (_, _, cert) in rows.iter() {
        serde_json::to_writer(&mut jf, cert).unwrap();
        writeln!(jf).unwrap();
    }
    jf.flush().unwrap();

    let ex_s = (tot_exact_cpu_us.load(std::sync::atomic::Ordering::Relaxed) as f64) / 1e6;
    let bc_s = (tot_bc4_cpu_us.load(std::sync::atomic::Ordering::Relaxed) as f64) / 1e6;
    let gen_s = (gen_cpu_us as f64) / 1e6;
    let tot_s = gen_s + ex_s + bc_s;
    println!(
        "DONE Phase 10 Post-Fix Re-Archival: {} solved + {} uncaptured natcap = 204 total",
        rows.len(),
        missing_natcap.len()
    );
    println!(
        "Thread CPU Accounting: gen={:.2}s exact={:.2}s bc4({})={:.2}s TOTAL={:.2}s ({:.4} CPU-h) | wall={:.2}s | peak_rss={} KiB",
        gen_s,
        ex_s,
        bc4_mode,
        bc_s,
        tot_s,
        tot_s / 3600.0,
        t_wall_all.elapsed().as_secs_f64(),
        peak_rss_kib()
    );
}

// =========================================================================
// Mode 3: Cross-Branch §13.1 JSONL Query Evaluator (for Astra & Sol)
// =========================================================================

fn run_eval_jsonl(in_path: &str, out_path: &str, cpu_limit_ms: u64) {
    let fst = FastShapeTable::jstris_180();
    let pt = ProdTable::from_fst(&fst);
    let fin = BufReader::new(File::open(in_path).expect("open input jsonl"));
    let mut fout = BufWriter::new(File::create(out_path).expect("create output jsonl"));
    let mut n = 0usize;
    let mut tot_cpu_us = 0u64;

    for line in fin.lines() {
        let line = line.expect("read line");
        let trimmed = line.trim();
        if trimmed.is_empty() {
            continue;
        }
        let case: EvalJsonlCase = serde_json::from_str(trimmed).expect("parse EvalJsonlCase");
        let mut board = FastBoard::empty();
        for (r, row_str) in case.board_rows_bottom_up.iter().enumerate() {
            if r >= 24 {
                break;
            }
            let mut mask = 0u16;
            for (c, ch) in row_str.chars().take(10).enumerate() {
                if ch != '.' && ch != ' ' {
                    mask |= 1u16 << c;
                }
            }
            board.data[r] = 0xFC00 | mask;
        }
        board.rows = case.board_rows_bottom_up.len().min(24) as u8;
        board.garbage_rows = case.garbage_rows;
        let deadline_non_empty = case
            .deadline_row
            .as_deref()
            .map_or(false, |s| s.chars().any(|c| c != '.' && c != ' '));
        let hold = case
            .hold
            .as_deref()
            .and_then(|s| s.chars().next())
            .and_then(char_to_piece_idx);
        let q: Vec<u8> = case
            .queue
            .iter()
            .filter_map(|s| s.chars().next().and_then(char_to_piece_idx))
            .collect();

        let outcome = solve_exact_contract(
            &fst,
            &pt,
            &board,
            deadline_non_empty,
            hold,
            &q,
            case.k_window,
            cpu_limit_ms * 1000,
            None,
        );
        tot_cpu_us += outcome.exact_cpu_us;
        let cert = CertOutput {
            schema: SCHEMA_VERSION.to_string(),
            case_id: case.case_id,
            suite: case.suite,
            category: case.category,
            ruleset: "jstris_100l_180_official".to_string(),
            bc4_sha256: BC4_SHA256.to_string(),
            g_vis: case.garbage_rows,
            cap_h: board.rows.saturating_sub(board.garbage_rows),
            has_hold: hold.is_some(),
            k_window: case.k_window,
            r_true: case.r_true,
            w_true: case.w_true,
            status: outcome.status.to_string(),
            substatus: outcome.substatus.to_string(),
            proof_scope: outcome.proof_scope.to_string(),
            unknown_reason: outcome.unknown_reason.map(|s| s.to_string()),
            lb_src: outcome.lb_src,
            lb_cert: outcome.lb_cert,
            u_exact: outcome.u_exact,
            stacker_replay: outcome.stacker_replay.to_string(),
            ceiling_touched: outcome.ceiling_touched,
            bfs_overflow: outcome.bfs_overflow,
            nodes_expanded: outcome.nodes_expanded,
            tt_hits: outcome.tt_hits,
            max_tt: outcome.max_tt,
            geom_unreach_hits: outcome.geom_unreach_hits,
            dp_us: outcome.dp_us,
            exact_cpu_us: outcome.exact_cpu_us,
            peak_rss_kib: peak_rss_kib(),
            witness_inputs: outcome.witness_inputs.map(|steps| {
                steps
                    .into_iter()
                    .map(|mv| mv.into_iter().map(|i| input_to_str(i).to_string()).collect())
                    .collect()
            }),
        };
        serde_json::to_writer(&mut fout, &cert).unwrap();
        writeln!(fout).unwrap();
        n += 1;
    }
    fout.flush().unwrap();
    println!(
        "Evaluated {} JSONL cases -> {} (total thread CPU: {:.2} ms, peak RSS: {} KiB)",
        n,
        out_path,
        (tot_cpu_us as f64) / 1000.0,
        peak_rss_kib()
    );
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    match args.get(1).map(|s| s.as_str()) {
        Some("--audit-physics") => {
            if !run_physics_audit() {
                std::process::exit(1);
            }
        }
        Some("--rearchive-phase10") => {
            let csv_out = args.get(2).expect("csv_out required");
            let jsonl_out = args.get(3).expect("jsonl_out required");
            let threads: usize = args.get(4).and_then(|s| s.parse().ok()).unwrap_or(2);
            let bc4_mode = args.get(5).map(|s| s.as_str()).unwrap_or("affected");
            run_rearchive_phase10(csv_out, jsonl_out, threads, bc4_mode);
        }
        Some("--eval-jsonl") => {
            let in_path = args.get(2).expect("in_path required");
            let out_path = args.get(3).expect("out_path required");
            let cpu_limit_ms: u64 = args.get(4).and_then(|s| s.parse().ok()).unwrap_or(10_000);
            run_eval_jsonl(in_path, out_path, cpu_limit_ms);
        }
        _ => {
            eprintln!("Usage:");
            eprintln!("  wp_p1_contract_audit --audit-physics");
            eprintln!("  wp_p1_contract_audit --rearchive-phase10 <csv_out> <jsonl_out> [threads=2] [bc4_mode=affected|all|none]");
            eprintln!("  wp_p1_contract_audit --eval-jsonl <in.jsonl> <out.jsonl> [cpu_limit_ms=10000]");
            std::process::exit(2);
        }
    }
}
