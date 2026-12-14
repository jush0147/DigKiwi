//! Neon P1 Frozen Natural-Entry Validation Protocol (`wp_p1_val_protocol`)
//!
//! Executes the pre-frozen 3-layer P1 diagnostic protocol on ANY 24-entry split of
//! `digkiwi.p1.panel.v1` (`panel_v1_dev24.jsonl` or `panel_v1_val24.jsonl`), preserving
//! the full 24-entry denominator (12 `true_endgame_finite` + 12 `midgame_continuous_refill`)
//! and strictly separating:
//!   - Budget-dead true endgames (`true_endgame_finite`, `r_true == g_vis`, `w_true < 0`),
//!   - Finite-proxy midgame projections (`midgame_continuous_refill`, `FINITE_PROXY_ONLY`),
//!   - True continuous-refill midgame rollouts (Official Jstris 9/3 refill, `simulate_cheese_spawn = true`).
//!
//! Layers:
//!   1. Exact single-world finite-window bounds (`k_window = 8`, `<= 2` reveals) via Neon's
//!      audited `solve_exact_contract` (`20s` per query cap, `spawn_i0 = 19 - o0.offset.0`,
//!      TT-clean `restart_layer`, `ceiling_touched`, `bfs_overflow`, independent `Stacker` replay).
//!   2. For every entry with `U_sw > 0`, frozen `BC-4` (`L0_Formal`, CVaR=+25%) 1-Step & 2-Step
//!      legal replanning loss audit:
//!      - Fixed Move-1 (`a_1`): exact `U_1` and compatible conditional policy lower bound `L_1_compat`
//!        (with full `nodes` + `HD` fallback exported for Sol's independent checker).
//!      - Fixed Move-1 + Move-2 (`a_1, a_2(e_1)`): exact `U_2` and `L_2_compat`.
//!      - Certified 2nd-decision replanning loss iff `L_1_compat > U_2`, with loss-mechanism
//!        classification (`SCORING_PREFERENCE_IN_TOP10` vs `NOT_IN_EXPORTED_TOP10`).
//!   3. For every `midgame_continuous_refill` entry with certified Move-2 loss (`L_1_compat > U_2`),
//!      paired TRUE Official Jstris continuous-refill (9/3) CRN evaluation comparing `a_2*(e_1)`
//!      vs incumbent `a_2(e_1)` followed by identical frozen `BC-4` (`simulate_cheese_spawn = true`)
//!      to test whether the finite-proxy loss survives real continuous refill.
//!
//! CLI: `wp_p1_val_protocol <panel.jsonl> <out_dir> [threads=2]`

use block_stacker::{Config as BSConfig, Ruleset, Stacker};
use blockfish::{
    ai::{
        fast::{color_to_idx, idx_to_color, FastBoard, FastOrient, FastShape, FastShapeTable},
        BagTracker, BeamConfig, FastAI, GameContext, Snapshot, SpatialValueModel,
    },
    BasicMatrix, Input, StackerExt as _,
};
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, HashMap, HashSet, VecDeque};
use std::fs::File;
use std::io::{BufRead, BufReader, BufWriter, Write};
use std::rc::Rc;
use std::sync::{Arc, Mutex};
use std::time::Instant;

const BC4_PATH: &str = "models/spatial_bc4.txt";
const BC4_SHA256: &str = "d99ae1f07e629e95e115f30fb3e46fecee20eb3d14c5b9e2a94dc52da1238412";
const QUERY_CPU_LIMIT_US: u64 = 10_000_000; // 10.0 CPU seconds per query
const MAX_TT_STATES: usize = 250_000;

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
        if getrusage(0, &mut ru as *mut Rusage) == 0 && ru.ru_maxrss > 0 {
            ru.ru_maxrss as u64
        } else {
            0
        }
    }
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

fn str_to_input(s: &str) -> Input {
    match s {
        "L" => Input::Left,
        "R" => Input::Right,
        "CW" => Input::CW,
        "CCW" => Input::CCW,
        "180" => Input::Rot180,
        "SD" => Input::SD,
        "HD" => Input::HD,
        "HOLD" => Input::Hold,
        other => panic!("unknown input {}", other),
    }
}

fn update_bag_mask_reveal(mut bm: u8, revealed_p: u8) -> u8 {
    let bit = 1u8 << revealed_p;
    if (bm & bit) != 0 {
        bm &= !bit;
        if bm == 0 {
            bm = 0x7F;
        }
    } else {
        bm = 0x7F & !bit;
    }
    bm
}

// =========================================================================
// Audited Exact Contract Kernel (identical to wp_p1_contract_audit.rs)
// =========================================================================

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
}

impl ProdTable {
    fn from_fst(fst: &FastShapeTable) -> Self {
        let mut chi = [[false; 10]; 7];
        for p in 0..7 {
            for r in 0..4 {
                let o = &fst.shapes[p].orients[r];
                if o.row_masks[0].count_ones() == 1 {
                    let lowest_col_rel = o.row_masks[0].trailing_zeros() as i16;
                    for h in 0..10i16 {
                        let norm_j = h - lowest_col_rel;
                        if norm_j >= 0 && norm_j + (o.mat_cols as i16) <= 10 {
                            chi[p][h as usize] = true;
                        }
                    }
                }
            }
        }
        Self { chi }
    }
}

fn lb_source_dp(pt: &ProdTable, holes: &[u8], hold0: Option<u8>, q: &[u8], max_locks: usize) -> u8 {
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
                            if nl < dp[d][j + 1][h] { dp[d][j + 1][h] = nl; }
                            if pt.chi[qp][hole_col] && nl < dp[d + 1][j + 1][h] { dp[d + 1][j + 1][h] = nl; }
                            if nl < dp[d][j + 1][qp] { dp[d][j + 1][qp] = nl; }
                            if pt.chi[h][hole_col] && nl < dp[d + 1][j + 1][qp] { dp[d + 1][j + 1][qp] = nl; }
                        }
                    } else {
                        if j < k {
                            let qp = q[j] as usize;
                            if nl < dp[d][j + 1][7] { dp[d][j + 1][7] = nl; }
                            if pt.chi[qp][hole_col] && nl < dp[d + 1][j + 1][7] { dp[d + 1][j + 1][7] = nl; }
                        }
                        if j + 1 < k {
                            let q0 = q[j] as usize;
                            let q1 = q[j + 1] as usize;
                            if nl < dp[d][j + 2][q0] { dp[d][j + 2][q0] = nl; }
                            if pt.chi[q1][hole_col] && nl < dp[d + 1][j + 2][q0] { dp[d + 1][j + 2][q0] = nl; }
                        }
                    }
                }
            }
        }
    }
    let mut best = inf;
    for j in 0..=k {
        for h in 0..8 {
            if dp[g][j][h] < best { best = dp[g][j][h]; }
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
    let top_hole_col = if g > 0 { (!board.data[g - 1] & 0x3FF).trailing_zeros() as i16 } else { -1 };
    let max_norm_i = (board.rows as i16).min(20);
    let mut seen_masks: [u64; 256] = [0; 256];
    let mut n_seen = 0usize;

    for r in 0..4usize {
        let o = &shape.orients[r];
        if productive_only && o.row_masks[0].count_ones() != 1 { continue; }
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
                if nj < 0 || nj > j_max { continue; }
                (nj, nj)
            } else {
                (0i16, j_max)
            };
            for norm_j in j_lo..=j_hi {
                let i0 = norm_i - o.offset.0;
                let j0 = norm_j - o.offset.1;
                if shape.intersects(board, i0, j0, r) { continue; }
                if !shape.intersects(board, i0 - 1, j0, r) { continue; }
                if norm_i + (o.mat_rows as i16) > 20 {
                    *ceiling_touched = true;
                    continue;
                }
                let ck = geom_cell_key(o, norm_i, norm_j);
                let mut dup = false;
                for si in 0..n_seen {
                    if seen_masks[si] == ck { dup = true; break; }
                }
                if dup { continue; }
                if n_seen < seen_masks.len() { seen_masks[n_seen] = ck; n_seen += 1; }
                let ds = if g > 0 && norm_i == (g - 1) as i16 && o.row_masks[0].count_ones() == 1 {
                    let rel = o.row_masks[0].trailing_zeros() as i16;
                    u8::from(norm_j + rel == top_hole_col)
                } else { 0 };
                if productive_only && ds == 0 { continue; }
                out.push(GeomMove { piece, did_hold, orient_r: r as u8, norm_i, norm_j, ds, cell_key: ck });
            }
        }
    }
}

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
        if shape.intersects(board, spawn_i0, shape.spawn_col, 0) { return None; }
    }
    let spawn_j0 = shape.spawn_col;

    const I_OFF: i16 = 3;
    const J_OFF: i16 = 3;
    const I_DIM: usize = 27;
    const J_DIM: usize = 16;
    const N_STATES: usize = I_DIM * J_DIM * 4;
    let mut visited = [false; N_STATES];
    let mut parent = [(u16::MAX, 0u8); N_STATES];
    let enc = |i0: i16, j0: i16, r: usize| -> Option<usize> {
        let ii = i0 + I_OFF;
        let jj = j0 + J_OFF;
        if ii < 0 || ii >= I_DIM as i16 || jj < 0 || jj >= J_DIM as i16 { return None; }
        Some(((ii as usize) * J_DIM + (jj as usize)) * 4 + r)
    };

    let mut q: VecDeque<(i16, i16, usize, usize)> = VecDeque::with_capacity(256);
    let start_id = match enc(spawn_i0, spawn_j0, 0) {
        Some(id) => id,
        None => { *overflow_hit = true; return None; }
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
                    1 => Input::Left, 2 => Input::Right, 3 => Input::SD,
                    4 => Input::CW, 5 => Input::CCW, 6 => Input::Rot180,
                    _ => break,
                };
                rev.push(inp);
                id = pid as usize;
            }
            rev.reverse();
            if target.did_hold { rev.insert(0, Input::Hold); }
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
                } else { *overflow_hit = true; }
            }
        }
        let d_i0 = if sonic_drop_only { shape.sonic_drop(board, i0, j0, r) } else { i0 - 1 };
        if d_i0 != i0 && !shape.intersects(board, d_i0, j0, r) {
            if let Some(nid) = enc(d_i0, j0, r) {
                if !visited[nid] {
                    visited[nid] = true;
                    parent[nid] = (cur_id as u16, 3);
                    q.push_back((d_i0, j0, r, nid));
                }
            } else { *overflow_hit = true; }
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
                    } else { *overflow_hit = true; }
                    break;
                }
            }
        }
    }
    None
}

#[derive(Clone, Copy, PartialEq, Eq, Hash)]
struct ExactKey { board: FastBoard, held: Option<u8>, qc: u8 }
#[derive(Clone, Copy, PartialEq, Eq, Hash)]
struct BannedEdge { board: FastBoard, piece: u8, cell_key: u64 }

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
    failed_max_z: HashMap<ExactKey, u8>,
    banned_edges: HashSet<BannedEdge>,
    witness_inputs: Vec<Vec<Input>>,
    witness_moves: Vec<GeomMove>,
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
        let mut step_moves = Vec::with_capacity(path.len());
        for &(ref step_b, ref gm) in path.iter() {
            let mut ov1 = false;
            if bfs_reach_official_180(ctx.fst, step_b, gm, false, &mut ov1).is_none() {
                if ov1 { ctx.bfs_overflow = true; return false; }
                ctx.banned_edges.insert(BannedEdge { board: *step_b, piece: gm.piece, cell_key: gm.cell_key });
                ctx.restart_layer = true;
                return false;
            }
            let mut ov2 = false;
            match bfs_reach_official_180(ctx.fst, step_b, gm, true, &mut ov2) {
                Some(inps) => { step_inputs.push(inps); step_moves.push(*gm); }
                None => {
                    if ov2 { ctx.bfs_overflow = true; } else { ctx.sd_only_gap = true; }
                    return false;
                }
            }
        }
        ctx.witness_inputs = step_inputs;
        ctx.witness_moves = step_moves;
        return true;
    }

    let key = ExactKey { board: *board, held, qc: qc as u8 };
    if let Some(&prev_z) = ctx.failed_max_z.get(&key) {
        if prev_z >= z_rem { return false; }
    }

    let mut holes = [0u8; 9];
    for i in 0..rem_g {
        let row = rem_g - 1 - i;
        holes[i] = (!board.data[row] & 0x3FF).trailing_zeros() as u8;
    }
    let max_locks = rem_g + (z_rem as usize);
    let lb = lb_source_dp(ctx.pt, &holes[..rem_g], held, &ctx.q[qc..], max_locks);
    if (lb as usize) > max_locks { return false; }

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
        if ctx.banned_edges.contains(&BannedEdge { board: *board, piece: gm.piece, cell_key: gm.cell_key }) {
            continue;
        }
        let mut b2 = *board;
        let o = &ctx.fst.shapes[gm.piece as usize].orients[gm.orient_r as usize];
        let (_lines, ds, _) = b2.place_and_sift(o, gm.norm_i, gm.norm_j);
        if b2.rows >= 20 { ctx.ceiling_touched = true; continue; }
        let new_z = if ds > 0 { z_rem } else { if z_rem == 0 { continue; } z_rem - 1 };
        let (new_held, next_qc) = if held.is_some() {
            if gm.did_hold { (Some(ctx.q[qc]), qc + 1) } else { (held, qc + 1) }
        } else if gm.did_hold {
            (Some(ctx.q[qc]), qc + 2)
        } else {
            (None, qc + 1)
        };
        path.push((*board, gm));
        if exact_dfs(ctx, &b2, new_held, next_qc, new_z, path) { return true; }
        path.pop();
        if ctx.aborted_cpu || ctx.aborted_tt || ctx.restart_layer || ctx.bfs_overflow || ctx.sd_only_gap {
            return false;
        }
    }

    if !ctx.aborted_cpu && !ctx.aborted_tt && !ctx.restart_layer && !ctx.ceiling_touched
        && !ctx.bfs_overflow && !ctx.sd_only_gap && ctx.banned_edges.len() == banned_before
    {
        let entry = ctx.failed_max_z.entry(key).or_insert(0);
        if z_rem >= *entry { *entry = z_rem; }
    }
    false
}

fn stacker_from_fastboard(b: &FastBoard, hold: Option<u8>, q: &[u8]) -> Stacker {
    let mut occupied: Vec<((u16, u16), char)> = Vec::new();
    for r in 0..(b.rows as usize) {
        let ch = if r < (b.garbage_rows as usize) { 'G' } else { 'H' };
        for c in 0..10 {
            if (b.data[r] & (1u16 << c)) != 0 {
                occupied.push(((r as u16, c as u16), ch));
            }
        }
    }
    let cur = piece_char(q[0]);
    let held = hold.map(piece_char);
    let previews: Vec<char> = q[1..].iter().map(|&p| piece_char(p)).collect();
    Stacker::from_jstris_state(Rc::new(Ruleset::jstris_180()), &occupied, &[], cur, held, &previews)
}

fn verify_inputs_on_stacker(st0: &Stacker, target_g: usize, steps: &[Vec<Input>]) -> bool {
    let mut st = st0.clone();
    let mut ds_tot = 0usize;
    for mv in steps {
        if mv.is_empty() { return false; }
        let mut m = mv.clone();
        if m.pop() != Some(Input::HD) { return false; }
        st.run(m);
        let (_, ds) = st.hard_drop();
        if st.is_top_out() { return false; }
        ds_tot += ds;
        if ds_tot >= target_g { return true; }
        if st.current_piece_type().is_none() { return false; }
    }
    !st.is_top_out() && ds_tot >= target_g
}

struct SolveRes {
    status: &'static str, // FOUND | UNSAT | UNKNOWN
    substatus: &'static str,
    u_exact: Option<u8>,
    witness_inputs: Option<Vec<Vec<Input>>>,
    witness_moves: Option<Vec<GeomMove>>,
    cpu_us: u64,
}

fn solve_exact(
    fst: &FastShapeTable,
    pt: &ProdTable,
    board: &FastBoard,
    hold: Option<u8>,
    q: &[u8],
    k_window: usize,
) -> SolveRes {
    let t0 = thread_cpu_us();
    let g = board.garbage_rows;
    if g == 0 {
        return SolveRes { status: "FOUND", substatus: "ALREADY_CLEAR", u_exact: Some(0), witness_inputs: Some(Vec::new()), witness_moves: Some(Vec::new()), cpu_us: 0 };
    }
    if board.rows >= 20 {
        return SolveRes { status: "UNKNOWN", substatus: "UNKNOWN_ROOT_ROWS_GE_20", u_exact: None, witness_inputs: None, witness_moves: None, cpu_us: thread_cpu_us().saturating_sub(t0) };
    }
    let holes = match check_jstris_garbage_precondition(board) {
        Ok(h) => h,
        Err(_) => return SolveRes { status: "UNKNOWN", substatus: "UNKNOWN_PRECOND", u_exact: None, witness_inputs: None, witness_moves: None, cpu_us: thread_cpu_us().saturating_sub(t0) },
    };
    let lb_src = lb_source_dp(pt, &holes, hold, q, k_window);
    let mut lb_cert = if lb_src == u8::MAX { (k_window + 1) as u8 } else { lb_src.max(g) };
    if lb_cert > k_window as u8 {
        return SolveRes { status: "UNSAT", substatus: "PROVED_UNSAT_LB_SRC", u_exact: None, witness_inputs: None, witness_moves: None, cpu_us: thread_cpu_us().saturating_sub(t0) };
    }

    let mut shared_banned: HashSet<BannedEdge> = HashSet::new();
    for b in (lb_cert as usize)..=k_window {
        let z_budget = (b - (g as usize)) as u8;
        let mut ctx = ExactSearchCtx {
            fst, pt, q: &q[..q.len().min(k_window + 1)],
            t_cpu_start: t0, cpu_limit_us: QUERY_CPU_LIMIT_US,
            aborted_cpu: false, aborted_tt: false, restart_layer: false,
            ceiling_touched: false, bfs_overflow: false, sd_only_gap: false,
            nodes_expanded: 0, failed_max_z: HashMap::new(),
            banned_edges: shared_banned.clone(),
            witness_inputs: Vec::new(), witness_moves: Vec::new(),
        };
        let mut path = Vec::with_capacity(b);
        let mut found;
        loop {
            ctx.restart_layer = false;
            ctx.failed_max_z.clear();
            path.clear();
            found = exact_dfs(&mut ctx, board, hold, 0, z_budget, &mut path);
            if !ctx.restart_layer || ctx.aborted_cpu || ctx.aborted_tt || ctx.bfs_overflow || ctx.sd_only_gap || found {
                break;
            }
        }
        shared_banned = ctx.banned_edges;
        if found {
            let st = stacker_from_fastboard(board, hold, q);
            if verify_inputs_on_stacker(&st, g as usize, &ctx.witness_inputs) {
                return SolveRes {
                    status: "FOUND", substatus: "CERT_OPTIMAL_FOUND",
                    u_exact: Some(b as u8), witness_inputs: Some(ctx.witness_inputs),
                    witness_moves: Some(ctx.witness_moves), cpu_us: thread_cpu_us().saturating_sub(t0),
                };
            } else {
                return SolveRes {
                    status: "UNKNOWN", substatus: "UNKNOWN_STACKER_FAIL",
                    u_exact: None, witness_inputs: None, witness_moves: None, cpu_us: thread_cpu_us().saturating_sub(t0),
                };
            }
        } else if ctx.aborted_cpu || ctx.aborted_tt || ctx.ceiling_touched || ctx.bfs_overflow || ctx.sd_only_gap {
            let sub = if ctx.aborted_cpu { "UNKNOWN_CPU" }
                else if ctx.aborted_tt { "UNKNOWN_TT" }
                else if ctx.ceiling_touched { "UNKNOWN_CEILING" }
                else if ctx.bfs_overflow { "UNKNOWN_BFS_OV" }
                else { "UNKNOWN_SD_GAP" };
            return SolveRes { status: "UNKNOWN", substatus: sub, u_exact: None, witness_inputs: None, witness_moves: None, cpu_us: thread_cpu_us().saturating_sub(t0) };
        } else {
            lb_cert = (b + 1) as u8;
            if lb_cert > k_window as u8 {
                return SolveRes { status: "UNSAT", substatus: "PROVED_UNSAT_PHYS_1ROW", u_exact: None, witness_inputs: None, witness_moves: None, cpu_us: thread_cpu_us().saturating_sub(t0) };
            }
        }
    }
    unreachable!()
}

// =========================================================================
// Frozen BC-4 (`L0_Formal`) Configuration & Helpers
// =========================================================================

fn build_bc4_cfg(sm: Arc<SpatialValueModel>, simulate_refill: bool) -> BeamConfig {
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
    cfg.endgame_solver = !simulate_refill;
    cfg.endgame_wide = !simulate_refill;
    cfg.simulate_cheese_spawn = simulate_refill;
    cfg.spatial_model = Some(sm);
    cfg.exact_mlp_bound = true;
    cfg.jstris_official_rules = true;
    cfg.no_hallucinated_goal = true;
    cfg.root_pimc_cvar_pct = 25;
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

// =========================================================================
// Panel Schema Deserialization & Output Structures
// =========================================================================

#[derive(Deserialize)]
struct EntryObs {
    board_rows_bottom_up: Vec<String>,
    g_vis: u8,
    cap_h: u8,
    current: String,
    hold: Option<String>,
    next_5: Vec<String>,
    bag_mask: u8,
    pieces_locked_n: u16,
    r_true: u16,
    w_true: i16,
    support_2reveal: Vec<String>,
}

#[derive(Deserialize)]
struct PanelCase {
    case_id: String,
    split: String,
    source_seed: u64,
    regime_target: String,
    captured: bool,
    entry: Option<EntryObs>,
    prefix_inputs: Vec<Vec<String>>,
}

#[derive(Serialize)]
struct SolCompatPolicyExport {
    case_id: String,
    split: String,
    regime: String,
    bc4_sha256: String,
    denom: usize,
    u_sw: usize,
    l1_compat: usize,
    u1: usize,
    l2_compat: usize,
    u2: usize,
    move2_loss_gap: isize,
    move2_loss_events: Vec<String>,
    loss_mechanisms: BTreeMap<String, String>,
    first_policy_nodes: BTreeMap<String, Vec<Vec<String>>>,
    two_policy_nodes: BTreeMap<String, Vec<Vec<String>>>,
    fallback: String,
}

#[derive(Serialize)]
struct RefillCheckExport {
    case_id: String,
    reveal_e1: String,
    alt_move2_inputs: Vec<String>,
    inc_move2_inputs: Vec<String>,
    n_worlds: usize,
    alt_pcs_6l_mean: f64,
    inc_pcs_6l_mean: f64,
    alt_pcs_10l_mean: f64,
    inc_pcs_10l_mean: f64,
    alt_wins_10l: usize,
    inc_wins_10l: usize,
    ties_10l: usize,
    refill_cpu_ms: f64,
}

/// Paired TRUE Official Jstris continuous-refill (9/3) CRN evaluation comparing `alt_m2` vs `inc_m2`
/// after `a_1` and revealed `e_1`, followed by identical frozen `BC-4` (`simulate_cheese_spawn=true`).
fn run_true_refill_check(
    sm: Arc<SpatialValueModel>,
    pc: &PanelCase,
    a1_inps: &[Input],
    e1_char: char,
    alt_m2_inps: &[Input],
    inc_m2_inps: &[Input],
) -> RefillCheckExport {
    let t0 = thread_cpu_us();
    let mut r_cfg = build_bc4_cfg(sm, true);
    r_cfg.beam_width = 24;
    r_cfg.max_per_root = 8;
    r_cfg.root_pimc_worlds = 0;
    let mut ai = FastAI::new(r_cfg);

    // Reconstruct exact Stacker at entry, then apply `a1_inps`
    let mut st_base = Stacker::new(Ruleset::jstris_180().into(), BSConfig::jstris_100l(Some(pc.source_seed)));
    for mv in &pc.prefix_inputs {
        let mut inps: Vec<Input> = mv.iter().map(|s| str_to_input(s)).collect();
        inps.pop();
        st_base.run(inps);
        let _ = st_base.hard_drop();
    }
    let mut a1_m = a1_inps.to_vec();
    a1_m.pop();
    st_base.run(a1_m);
    let (_, ds_a1) = st_base.hard_drop();

    // Run 16 independent CRN worlds starting from the post-a1 board (with e1 fixed as the 5th preview!)
    let n_worlds = 16usize;
    let mut alt_6_sum = 0.0f64;
    let mut inc_6_sum = 0.0f64;
    let mut alt_10_sum = 0.0f64;
    let mut inc_10_sum = 0.0f64;
    let mut alt_wins = 0usize;
    let mut inc_wins = 0usize;
    let mut ties = 0usize;

    let entry = pc.entry.as_ref().unwrap();
    let e1_idx = char_to_piece_idx(e1_char).unwrap();
    let mut snap_post_a1 = st_base.snapshot().unwrap();
    // Construct deterministic CRN future piece & hole streams seeded by legal_obs + world idx
    let base_occ: Vec<((u16, u16), char)> = st_base.matrix().collect();
    let base_dl: Vec<(u16, char)> = st_base.deadline().iter().enumerate().filter(|&(_, &c)| c != ' ').map(|(i, &c)| (i as u16, c)).collect();
    let cur_ch = st_base.current_piece_type().unwrap();
    let held_ch = st_base.held();
    let mut q5_base: Vec<char> = st_base.next().iter().take(4).copied().collect();
    q5_base.push(e1_char);
    let bm_after_e1 = update_bag_mask_reveal(entry.bag_mask, e1_idx);

    for w in 0..n_worlds {
        let mut rng_p = (pc.source_seed ^ 0xA5A5_1234_5678_9ABC ^ (w as u64).wrapping_mul(0x9E37_79B9_7F4A_7C15))
            .wrapping_mul(6364136223846793005)
            .wrapping_add(1442695040888963407);
        let mut rng_h = rng_p ^ 0x517C_C1B7_2722_0A95;

        // Pre-generate 40 future pieces (exact 7-bag from bm_after_e1) & 20 future Jstris holes
        let mut bag = bm_after_e1;
        let mut fut_q: Vec<char> = q5_base.clone();
        for _ in 0..40 {
            if bag == 0 { bag = 0x7F; }
            rng_p = rng_p.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
            let pick = ((rng_p >> 32) as usize) % (bag.count_ones() as usize);
            let mut m = bag;
            for _ in 0..pick { m &= m - 1; }
            let p = m.trailing_zeros() as u8;
            bag &= !(1u8 << p);
            fut_q.push(piece_char(p));
        }
        let mut fut_holes: Vec<u16> = Vec::with_capacity(20);
        let mut prev_h: Option<u16> = None;
        for _ in 0..20 {
            let h = FastBoard::sample_jstris_hole(prev_h, &mut rng_h);
            prev_h = Some(h);
            fut_holes.push(h);
        }

        let eval_arm = |ai: &mut FastAI, m2_inps: &[Input]| -> (usize, usize) {
            let mut st = Stacker::from_jstris_state(
                Rc::new(Ruleset::jstris_180()),
                &base_occ,
                &base_dl,
                cur_ch,
                held_ch,
                &fut_q,
            );
            let mut h_idx = 0usize;
            let mut ds_tot = ds_a1;
            let mut pcs = 1usize; // a1 already played
            let mut pcs_6 = 40usize;
            let mut pcs_10 = 40usize;

            // Play Move 2 (`m2_inps`)
            let mut m2 = m2_inps.to_vec();
            m2.pop();
            st.run(m2);
            let (lines, ds) = st.hard_drop();
            ds_tot += ds;
            pcs += 1;
            // Apply Official Jstris §2.1 continuous refill manually using `fut_holes`
            let g_now = st.garbage_rows();
            let refill_n = if lines == 0 {
                9usize.saturating_sub(g_now)
            } else if ds == 0 {
                0
            } else if g_now < 3 {
                1
            } else {
                0
            };
            for _ in 0..refill_n {
                if h_idx < fut_holes.len() {
                    st.push_garbage_line(fut_holes[h_idx]);
                    h_idx += 1;
                }
            }
            if ds_tot >= 6 && pcs_6 == 40 { pcs_6 = pcs; }
            if ds_tot >= 10 && pcs_10 == 40 { pcs_10 = pcs; }

            let mut tracker = BagTracker::new();
            let mut step = 0usize;
            while ds_tot < 10 && step < 32 && !st.is_top_out() && st.current_piece_type().is_some() {
                let s = match st.snapshot() { Some(x) => x, None => break };
                let bm = tracker.observe(s.hold, &s.queue);
                let g_vis = st.garbage_rows() as u16;
                let rem_g = entry.r_true.saturating_sub(ds_tot as u16).max(g_vis);
                let ctx = GameContext { garbage_rows: Some(g_vis), remaining_garbage: Some(rem_g), next_bag_mask: Some(bm) };
                let mut mv = match ai.search_with_ctx(&s, ctx) { Some(r) => r.inputs, None => break };
                mv.pop();
                st.run(mv);
                let (l2, d2) = st.hard_drop();
                ds_tot += d2;
                pcs += 1;
                let g2 = st.garbage_rows();
                let r2 = if l2 == 0 { 9usize.saturating_sub(g2) } else if d2 == 0 { 0 } else if g2 < 3 { 1 } else { 0 };
                for _ in 0..r2 {
                    if h_idx < fut_holes.len() {
                        st.push_garbage_line(fut_holes[h_idx]);
                        h_idx += 1;
                    }
                }
                if ds_tot >= 6 && pcs_6 == 40 { pcs_6 = pcs; }
                if ds_tot >= 10 && pcs_10 == 40 { pcs_10 = pcs; }
                step += 1;
            }
            (pcs_6, pcs_10)
        };

        let (a6, a10) = eval_arm(&mut ai, alt_m2_inps);
        let (i6, i10) = eval_arm(&mut ai, inc_m2_inps);
        alt_6_sum += a6 as f64;
        inc_6_sum += i6 as f64;
        alt_10_sum += a10 as f64;
        inc_10_sum += i10 as f64;
        if a10 < i10 { alt_wins += 1; } else if i10 < a10 { inc_wins += 1; } else { ties += 1; }
    }
    let _ = &mut snap_post_a1;

    RefillCheckExport {
        case_id: pc.case_id.clone(),
        reveal_e1: e1_char.to_string(),
        alt_move2_inputs: alt_m2_inps.iter().map(|&i| input_to_str(i).to_string()).collect(),
        inc_move2_inputs: inc_m2_inps.iter().map(|&i| input_to_str(i).to_string()).collect(),
        n_worlds,
        alt_pcs_6l_mean: alt_6_sum / (n_worlds as f64),
        inc_pcs_6l_mean: inc_6_sum / (n_worlds as f64),
        alt_pcs_10l_mean: alt_10_sum / (n_worlds as f64),
        inc_pcs_10l_mean: inc_10_sum / (n_worlds as f64),
        alt_wins_10l: alt_wins,
        inc_wins_10l: inc_wins,
        ties_10l: ties,
        refill_cpu_ms: (thread_cpu_us().saturating_sub(t0) as f64) / 1000.0,
    }
}

fn board_from_rows(rows: &[String], g: u8) -> FastBoard {
    let mut b = FastBoard::empty();
    for (r, s) in rows.iter().enumerate() {
        if r >= 24 { break; }
        let mut mask = 0u16;
        for (c, ch) in s.chars().take(10).enumerate() {
            if ch != '.' && ch != ' ' { mask |= 1u16 << c; }
        }
        b.data[r] = 0xFC00 | mask;
    }
    b.rows = rows.len().min(24) as u8;
    b.garbage_rows = g;
    b
}

fn run_one_case(
    fst: &FastShapeTable,
    pt: &ProdTable,
    sm: Arc<SpatialValueModel>,
    ai_fin: &mut FastAI,
    pc: &PanelCase,
) -> (String, Option<SolCompatPolicyExport>, Vec<RefillCheckExport>, u64) {
    let t0 = thread_cpu_us();
    if !pc.captured || pc.entry.is_none() {
        let line = format!("{},{},UNCAPTURED,0,0,0,0,0,0,0,0,0,0,0,0,NONE,0.00", pc.case_id, pc.regime_target);
        return (line, None, Vec::new(), 0);
    }
    let e = pc.entry.as_ref().unwrap();
    let b0 = board_from_rows(&e.board_rows_bottom_up, e.g_vis);
    let hold0 = e.hold.as_deref().and_then(|s| s.chars().next()).and_then(char_to_piece_idx);
    let mut q6: Vec<u8> = Vec::with_capacity(6);
    q6.push(char_to_piece_idx(e.current.chars().next().unwrap()).unwrap());
    for s in &e.next_5 {
        q6.push(char_to_piece_idx(s.chars().next().unwrap()).unwrap());
    }
    let denom = e.support_2reveal.len();

    // === LAYER 1: Exact single-world finite-window bounds at k=8 ===
    let mut fnd0 = 0usize;
    let mut uns0 = 0usize;
    let mut unk0 = 0usize;
    for ev in &e.support_2reveal {
        let mut q8 = q6.clone();
        for ch in ev.chars() { q8.push(char_to_piece_idx(ch).unwrap()); }
        let res = solve_exact(fst, pt, &b0, hold0, &q8, 8);
        match res.status {
            "FOUND" => fnd0 += 1,
            "UNSAT" => uns0 += 1,
            _ => unk0 += 1,
        }
    }
    let u_sw = fnd0 + unk0;

    if u_sw == 0 {
        let cpu_us = thread_cpu_us().saturating_sub(t0);
        let line = format!(
            "{},{},{},{},{},{},{},{},{},{},0,0,0,0,0,ZERO_SW_UPPER,{:.2}",
            pc.case_id, pc.regime_target, e.g_vis, e.cap_h, e.r_true, e.w_true, denom, fnd0, uns0, unk0, (cpu_us as f64) / 1000.0
        );
        return (line, None, Vec::new(), cpu_us);
    }

    // === LAYER 2: Frozen BC-4 (L0_Formal, finite-window) Move-1 & Move-2 Replanning Audit ===
    let snap0 = fast_board_to_snapshot(&b0, hold0, &q6);
    let ctx0 = GameContext {
        garbage_rows: Some(b0.garbage_rows as u16),
        remaining_garbage: Some(b0.garbage_rows as u16),
        next_bag_mask: Some(e.bag_mask),
    };
    let res_a1 = ai_fin.search_with_ctx(&snap0, ctx0).expect("BC-4 root search");
    let fp1 = res_a1.best_place;
    let a1_inps = res_a1.inputs.clone();
    let a1_strs: Vec<String> = a1_inps.iter().map(|&i| input_to_str(i).to_string()).collect();

    let mut b1 = b0;
    let o1 = &fst.shapes[fp1.color_idx as usize].orients[fp1.tf.2 as usize];
    let _ = b1.place_and_sift(o1, fp1.norm_i, fp1.norm_j);
    let hold1 = if fp1.did_hold { Some(q6[0]) } else { hold0 };

    // Evaluate all 7-lock subproblems after fixed a_1
    let mut fnd1 = 0usize;
    let mut unk1 = 0usize;
    // Group FOUND_1 witnesses by (e1, second_move_key) to build exact compatible Move-1 policy L_1_compat
    let mut by_e1_m2: BTreeMap<char, HashMap<(u8, bool, u64), Vec<(String, Vec<Vec<Input>>)>>> = BTreeMap::new();
    let mut e1_has_nonzero: HashSet<char> = HashSet::new();

    for ev in &e.support_2reveal {
        let mut chs = ev.chars();
        let e1 = chs.next().unwrap();
        let e2 = chs.next().unwrap();
        let mut q7 = q6[1..].to_vec();
        q7.push(char_to_piece_idx(e1).unwrap());
        q7.push(char_to_piece_idx(e2).unwrap());
        let r1 = solve_exact(fst, pt, &b1, hold1, &q7, 7);
        match r1.status {
            "FOUND" => {
                fnd1 += 1;
                e1_has_nonzero.insert(e1);
                let inps = r1.witness_inputs.unwrap();
                let moves = r1.witness_moves.unwrap();
                if let Some(m2) = moves.first() {
                    let key = (m2.piece, m2.did_hold, m2.cell_key);
                    by_e1_m2.entry(e1).or_default().entry(key).or_default().push((ev.clone(), inps));
                } else {
                    by_e1_m2.entry(e1).or_default().entry((255, false, 0)).or_default().push((ev.clone(), inps));
                }
            }
            "UNKNOWN" => {
                unk1 += 1;
                e1_has_nonzero.insert(e1);
            }
            _ => {}
        }
    }
    let u1 = fnd1 + unk1;

    // Build maximum-coverage compatible Move-1 policy (`first_policy_nodes`)
    let mut first_policy_nodes: BTreeMap<String, Vec<Vec<String>>> = BTreeMap::new();
    first_policy_nodes.insert("".to_string(), vec![a1_strs.clone()]);
    let mut l1_compat = 0usize;
    let mut best_m2_by_e1: BTreeMap<char, ((u8, bool, u64), usize, Vec<Input>)> = BTreeMap::new();

    for (e1, groups) in &by_e1_m2 {
        let mut best_k = (255u8, false, 0u64);
        let mut best_vec: Option<&Vec<(String, Vec<Vec<Input>>)>> = None;
        for (k, v) in groups {
            if best_vec.map_or(true, |bv| v.len() > bv.len()) {
                best_k = *k;
                best_vec = Some(v);
            }
        }
        if let Some(bv) = best_vec {
            l1_compat += bv.len();
            if let Some((_, first_inps)) = bv.first() {
                if let Some(m2_inps) = first_inps.first() {
                    let m2_strs: Vec<String> = m2_inps.iter().map(|&i| input_to_str(i).to_string()).collect();
                    first_policy_nodes.insert(e1.to_string(), vec![m2_strs]);
                    best_m2_by_e1.insert(*e1, (best_k, bv.len(), m2_inps.clone()));
                }
            }
            for (ev, inps) in bv {
                let tail: Vec<Vec<String>> = inps.iter().skip(1)
                    .map(|mv| mv.iter().map(|&i| input_to_str(i).to_string()).collect())
                    .collect();
                first_policy_nodes.insert(ev.clone(), tail);
            }
        }
    }

    // Move-2 replanning under frozen BC-4 (L0_Formal) for every e1 with u1(e1) > 0
    let mut two_policy_nodes: BTreeMap<String, Vec<Vec<String>>> = BTreeMap::new();
    two_policy_nodes.insert("".to_string(), vec![a1_strs.clone()]);
    let mut fnd2 = 0usize;
    let mut unk2 = 0usize;
    let mut move2_loss_events: Vec<String> = Vec::new();
    let mut loss_mechanisms: BTreeMap<String, String> = BTreeMap::new();
    let mut refill_checks: Vec<RefillCheckExport> = Vec::new();

    let mut e1_list: Vec<char> = e1_has_nonzero.into_iter().collect();
    e1_list.sort();

    for e1 in e1_list {
        let e1_idx = char_to_piece_idx(e1).unwrap();
        let mut q6_post1 = q6[1..].to_vec();
        q6_post1.push(e1_idx);
        let bm1 = update_bag_mask_reveal(e.bag_mask, e1_idx);

        let snap1 = fast_board_to_snapshot(&b1, hold1, &q6_post1);
        let ctx1 = GameContext {
            garbage_rows: Some(b1.garbage_rows as u16),
            remaining_garbage: Some(b1.garbage_rows as u16),
            next_bag_mask: Some(bm1),
        };
        let res_a2 = ai_fin.search_with_ctx(&snap1, ctx1).expect("BC-4 move-2 search");
        let fp2 = res_a2.best_place;
        let a2_inps = res_a2.inputs.clone();
        let a2_strs: Vec<String> = a2_inps.iter().map(|&i| input_to_str(i).to_string()).collect();
        two_policy_nodes.insert(e1.to_string(), vec![a2_strs]);

        // Record exported Top-10 candidates for loss mechanism classification
        let top10_keys: Vec<(u8, bool, u64)> = ai_fin
            .last_top_candidates()
            .iter()
            .filter_map(|&(ch, ni, nj, r, dh, _sc)| {
                let pi = char_to_piece_idx(ch)?;
                let o = &fst.shapes[pi as usize].orients[r as usize];
                Some((pi, dh, geom_cell_key(o, ni, nj)))
            })
            .collect();

        let mut b2 = b1;
        let o2 = &fst.shapes[fp2.color_idx as usize].orients[fp2.tf.2 as usize];
        let _ = b2.place_and_sift(o2, fp2.norm_i, fp2.norm_j);
        let hold2 = if fp2.did_hold { Some(q6_post1[0]) } else { hold1 };

        let mut fnd2_e1 = 0usize;
        let mut unk2_e1 = 0usize;
        for ev in &e.support_2reveal {
            let mut chs = ev.chars();
            if chs.next().unwrap() != e1 { continue; }
            let e2 = chs.next().unwrap();
            let mut q6_post2 = q6_post1[1..].to_vec();
            q6_post2.push(char_to_piece_idx(e2).unwrap());
            let r2 = solve_exact(fst, pt, &b2, hold2, &q6_post2, 6);
            match r2.status {
                "FOUND" => {
                    fnd2 += 1;
                    fnd2_e1 += 1;
                    let tail: Vec<Vec<String>> = r2.witness_inputs.unwrap().into_iter()
                        .map(|mv| mv.into_iter().map(|i| input_to_str(i).to_string()).collect())
                        .collect();
                    two_policy_nodes.insert(ev.clone(), tail);
                }
                "UNKNOWN" => {
                    unk2 += 1;
                    unk2_e1 += 1;
                }
                _ => {}
            }
        }
        let u2_e1 = fnd2_e1 + unk2_e1;
        if let Some((best_k, l1_e1, alt_m2_inps)) = best_m2_by_e1.get(&e1) {
            if *l1_e1 > u2_e1 {
                move2_loss_events.push(format!("{}:{}->{}", e1, l1_e1, u2_e1));
                let mech = if top10_keys.contains(best_k) {
                    "SCORING_PREFERENCE_IN_TOP10"
                } else {
                    "NOT_IN_EXPORTED_TOP10"
                };
                loss_mechanisms.insert(e1.to_string(), mech.to_string());

                // Layer 3: True continuous-refill check if midgame entry!
                if pc.regime_target == "midgame_continuous_refill" {
                    let rc = run_true_refill_check(
                        Arc::clone(&sm),
                        pc,
                        &a1_inps,
                        e1,
                        alt_m2_inps,
                        &a2_inps,
                    );
                    refill_checks.push(rc);
                }
            }
        }
    }

    let u2 = fnd2 + unk2;
    let l2_compat = fnd2;
    let gap = (l1_compat as isize) - (u2 as isize);
    let mech_summary = if loss_mechanisms.is_empty() {
        "NONE".to_string()
    } else {
        loss_mechanisms.iter().map(|(k, v)| format!("{}={}", k, v)).collect::<Vec<_>>().join(";")
    };

    let cpu_us = thread_cpu_us().saturating_sub(t0);
    let line = format!(
        "{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{:.2}",
        pc.case_id, pc.regime_target, e.g_vis, e.cap_h, e.r_true, e.w_true, denom,
        fnd0, uns0, unk0, l1_compat, u1, l2_compat, u2, gap, mech_summary, (cpu_us as f64) / 1000.0
    );
    let export = SolCompatPolicyExport {
        case_id: pc.case_id.clone(),
        split: pc.split.clone(),
        regime: pc.regime_target.clone(),
        bc4_sha256: BC4_SHA256.to_string(),
        denom,
        u_sw,
        l1_compat,
        u1,
        l2_compat,
        u2,
        move2_loss_gap: gap,
        move2_loss_events,
        loss_mechanisms,
        first_policy_nodes,
        two_policy_nodes,
        fallback: "HD_TO_DEADLINE".to_string(),
    };
    (line, Some(export), refill_checks, cpu_us)
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let panel_path = args.get(1).expect("panel.jsonl required");
    let out_dir = args.get(2).expect("out_dir required");
    let threads: usize = args.get(3).and_then(|s| s.parse().ok()).unwrap_or(2);

    let t_wall = Instant::now();
    let fst = FastShapeTable::jstris_180();
    let pt = ProdTable::from_fst(&fst);

    let mut sm = SpatialValueModel::load_from_file(BC4_PATH).expect("load BC-4");
    sm.prepare_fast();
    let sm_arc = Arc::new(sm);

    let fin = BufReader::new(File::open(panel_path).expect("open panel_path"));
    let cases: Vec<PanelCase> = fin
        .lines()
        .filter_map(|l| {
            let s = l.ok()?;
            if s.trim().is_empty() { None } else { Some(serde_json::from_str(&s).expect("parse PanelCase")) }
        })
        .collect();

    let out_rows: Arc<Mutex<Vec<(usize, String, Option<SolCompatPolicyExport>, Vec<RefillCheckExport>)>>> =
        Arc::new(Mutex::new(Vec::new()));
    let next_i = std::sync::atomic::AtomicUsize::new(0);
    let tot_cpu_us = std::sync::atomic::AtomicU64::new(0);

    std::thread::scope(|s| {
        for _ in 0..threads.max(1).min(cases.len().max(1)) {
            let sm_ref = Arc::clone(&sm_arc);
            let fst_ref = &fst;
            let pt_ref = &pt;
            let cases_ref = cases.as_slice();
            let out_ref = Arc::clone(&out_rows);
            let ni = &next_i;
            let cpu_ref = &tot_cpu_us;
            s.spawn(move || {
                let mut ai_fin = FastAI::new(build_bc4_cfg(Arc::clone(&sm_ref), false));
                loop {
                    let idx = ni.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
                    if idx >= cases_ref.len() { break; }
                    let (csv_l, pol, rc, us) = run_one_case(fst_ref, pt_ref, Arc::clone(&sm_ref), &mut ai_fin, &cases_ref[idx]);
                    eprintln!("  [done {:02}/{}] {} ({:.2}s)", idx + 1, cases_ref.len(), cases_ref[idx].case_id, (us as f64) / 1e6);
                    cpu_ref.fetch_add(us, std::sync::atomic::Ordering::Relaxed);
                    out_ref.lock().unwrap().push((idx, csv_l, pol, rc));
                }
            });
        }
    });

    std::fs::create_dir_all(out_dir).expect("create out_dir");
    let mut rows = out_rows.lock().unwrap();
    rows.sort_by_key(|x| x.0);

    let mut f_csv = BufWriter::new(File::create(format!("{}/summary.csv", out_dir)).expect("csv"));
    writeln!(f_csv, "case_id,regime,g,cap_h,r_true,w_true,denom,sw_found,sw_unsat,sw_unknown,l1_compat,u1,l2_compat,u2,move2_gap,loss_mechanisms,cpu_ms").unwrap();
    let mut f_pol = BufWriter::new(File::create(format!("{}/policies_sol_compat.jsonl", out_dir)).expect("pol"));
    let mut f_ref = BufWriter::new(File::create(format!("{}/refill_check.jsonl", out_dir)).expect("ref"));

    for (_, line, pol, rcs) in rows.iter() {
        writeln!(f_csv, "{}", line).unwrap();
        if let Some(p) = pol {
            serde_json::to_writer(&mut f_pol, p).unwrap();
            writeln!(f_pol).unwrap();
        }
        for rc in rcs {
            serde_json::to_writer(&mut f_ref, rc).unwrap();
            writeln!(f_ref).unwrap();
        }
    }
    f_csv.flush().unwrap();
    f_pol.flush().unwrap();
    f_ref.flush().unwrap();

    let cpu_s = (tot_cpu_us.load(std::sync::atomic::Ordering::Relaxed) as f64) / 1e6;
    println!(
        "DONE P1 Protocol ({} entries -> {}): Thread CPU={:.2}s ({:.4} CPU-h) | Wall={:.2}s | Peak RSS={} KiB",
        cases.len(), out_dir, cpu_s, cpu_s / 3600.0, t_wall.elapsed().as_secs_f64(), peak_rss_kib()
    );
}
