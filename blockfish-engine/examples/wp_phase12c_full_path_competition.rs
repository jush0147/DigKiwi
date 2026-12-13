//! Phase 12C: Complete Multi-Step Mathematical Local Path (`P_math`) + Exact Exit Board Competition
//! under Strictly Pre-Generated Independent-RNG CRN Worlds.
//!
//! Fresh locked unseen seeds: `690001..=690016` (16 seeds × 4 midgame depths `ds ∈ {15,35,55,75}` = 64 states).
//!
//! Strict methodological upgrades (per Phase 12A audit):
//! 1. Strictly pre-generated independent-RNG CRN worlds (`16` worlds/state):
//!    `world_pieces[w][..]` (from `rng_pieces`) and `world_holes[w][..]` (from `rng_holes`) are generated
//!    BEFORE evaluating any arm, eliminating all RNG coupling between refill count and future pieces.
//! 2. Explicit `top_out / fail` counters recorded separately for every arm (never silently masked).
//! 3. Three-way paired comparison on every state where `MathMidgameExpert` v2 finds a certified `d∈{2,3}` path `P_math` (`b = d + z <= K`):
//!    - `Arm 1 (BC4_Formal_Step1 + CommonCont)`: Move 1 = full `BC-4` (`root_pimc=16`), moves `2..9L` = common `M0` (`beam_width=24`).
//!    - `Arm 2 (MathFullPath_bSteps + CommonCont)`: Moves `1..b` = COMPLETE certified `b`-step exact path `P_math`
//!      (ZERO `BC-4` calls for `b` consecutive moves!), moves `b+1..9L` = SAME common `M0` (`beam_width=24`).
//!    - `Arm 3 (MathStep1_Only + CommonCont)`: Move 1 = `P_math[0]` only, moves `2..9L` = SAME common `M0` (`beam_width=24`).
//!    Comparing Arm 2 vs Arm 3 directly isolates the value of keeping the COMPLETE multi-step path & exact exit board!

use std::collections::{HashMap, VecDeque};
use std::sync::{Arc, Mutex};
use std::time::Instant;

use block_stacker::{Config as BSConfig, Ruleset, Stacker};
use blockfish::ai::beam::{BeamConfig, GameContext};
use blockfish::ai::fast::{color_to_idx, idx_to_color, FastBoard, FastOrient, FastShapeTable};
use blockfish::ai::spatial_val::SpatialValueModel;
use blockfish::ai::{FastAI, Snapshot};
use blockfish::{BasicMatrix, Color, Input, StackerExt};

const BC4_PATH: &str = "models/spatial_bc4.txt";
const SEED_BASE: u64 = 690001;
const NUM_SEEDS: usize = 16;
const TARGET_DS: [usize; 4] = [15, 35, 55, 75];
const MATH_CPU_LIMIT_US: u64 = 50_000; // 50 ms budget per state
const MATH_MAX_STATES: usize = 50_000;
const CRN_WORLDS: usize = 16;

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
) -> bool {
    let shape = &fst.shapes[gm.piece as usize];
    let mut spawn_i: i16 = 19 - (u_spawned as i16);
    let spawn_j: i16 = 3;
    let spawn_r: usize = 0;
    if shape.intersects(board, spawn_i, spawn_j, spawn_r) {
        if !shape.intersects(board, spawn_i + 1, spawn_j, spawn_r) {
            spawn_i += 1;
        } else {
            return false;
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
    let mut vis = vec![false; H * W * 4];
    let mut q: VecDeque<(i16, i16, usize)> = VecDeque::with_capacity(256);
    let s_idx = match encode(spawn_i, spawn_j, spawn_r) {
        Some(v) => v,
        None => return false,
    };
    vis[s_idx] = true;
    q.push_back((spawn_i, spawn_j, spawn_r));

    while let Some((i, j, r)) = q.pop_front() {
        let o = &shape.orients[r];
        if shape.intersects(board, i - 1, j, r) {
            let ni = i + o.offset.0;
            let nj = j + o.offset.1;
            if geom_cell_key(o, ni, nj) == gm.cell_key {
                return true;
            }
        }
        for &(di, dj) in &[(0i16, -1i16), (0, 1), (-1, 0)] {
            let ni = i + di;
            let nj = j + dj;
            if !shape.intersects(board, ni, nj, r) {
                if let Some(n_idx) = encode(ni, nj, r) {
                    if !vis[n_idx] {
                        vis[n_idx] = true;
                        q.push_back((ni, nj, r));
                    }
                }
            }
        }
        let rot_specs: [(usize, &[(i16, i16)]); 3] = [
            ((r + 1) & 3, &o.kicks_cw[..(o.n_kicks_cw as usize)]),
            ((r + 3) & 3, &o.kicks_ccw[..(o.n_kicks_ccw as usize)]),
            ((r + 2) & 3, &o.kicks_180[..(o.n_kicks_180 as usize)]),
        ];
        for (nr, kicks) in rot_specs {
            for &(ki, kj) in kicks {
                let ni = i + ki;
                let nj = j + kj;
                if !shape.intersects(board, ni, nj, nr) {
                    if let Some(n_idx) = encode(ni, nj, nr) {
                        if !vis[n_idx] {
                            vis[n_idx] = true;
                            q.push_back((ni, nj, nr));
                        }
                    }
                    break;
                }
            }
        }
    }
    false
}

/// Push `count` deterministic garbage rows from pre-generated `holes[hole_cursor..]` at row 0!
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
    z_used: u8,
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
    exits_eval: usize,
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
    z_used: u8,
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
        for &(ref sb, su, ref gm) in path.iter().skip(1) {
            if !bfs_reach_official_180(ctx.fst, sb, gm, su) {
                return;
            }
        }
        let b_pcs = path.len() as u8;
        let sc = score_midgame_exit(
            ctx.sm, board, held, ctx.q, qc, ctx.bag_mask, cleared_d, b_pcs, u_spawned, ctx.pre_holes,
        );
        ctx.exits_eval += 1;
        let better = match ctx.best_path {
            None => true,
            Some(ref bp) => sc < bp.score,
        };
        if better {
            ctx.best_path = Some(CertifiedPath {
                score: sc,
                cleared_d,
                z_used,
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
        let (new_z, new_zu) = if ds > 0 {
            (z_rem, z_used)
        } else {
            if z_rem == 0 {
                continue;
            }
            (z_rem - 1, z_used + 1)
        };
        let (new_held, next_qc) = if gm.did_hold {
            (Some(ctx.q[qc]), qc + 1)
        } else {
            (held, qc + 1)
        };
        path.push((*board, u_spawned, gm));
        path_enum_dfs(
            ctx, &b2, new_held, next_qc, new_d_rem, new_z,
            cleared_d + (ds as u8), new_zu, new_u, path,
        );
        path.pop();
        if ctx.aborted {
            return;
        }
    }
}

fn find_best_certified_path(
    fst: &FastShapeTable,
    pt: &ProdTable,
    sm: &SpatialValueModel,
    board: &FastBoard,
    hold: u8,
    q: &[u8],
    bag_mask: u8,
    k_win: usize,
    seed_hash: u64,
) -> (Option<CertifiedPath>, usize, f64) {
    let t0 = thread_cpu_us();
    // Pre-generate 4 independent Jstris hole streams for exit scoring
    let prev_h0 = if board.garbage_rows > 0 {
        Some((!board.data[0] & 0x3FF).trailing_zeros() as u16)
    } else {
        None
    };
    let mut pre_holes = [[0u16; 32]; 4];
    for w in 0..4 {
        let mut rng = seed_hash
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
        exits_eval: 0,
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
        .filter(|gm| bfs_reach_official_180(fst, board, gm, 0))
        .collect();
    legal_roots.sort_unstable_by_key(|m| (u8::from(m.ds == 0), m.norm_i));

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
            let (new_z, new_zu) = if ds > 0 { (z_tgt, 0) } else { (z_tgt - 1, 1) };
            let (new_held, next_qc) = if gm.did_hold { (Some(ctx.q[0]), 1) } else { (Some(hold), 1) };
            path.clear();
            path.push((*board, 0, gm));
            path_enum_dfs(
                &mut ctx, &b2, new_held, next_qc, new_d_rem, new_z,
                ds as u8, new_zu, add_u, &mut path,
            );
        }
    }

    let cpu_ms = (thread_cpu_us().saturating_sub(t0) as f64) / 1000.0;
    (ctx.best_path, ctx.exits_eval, cpu_ms)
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

struct PreGenWorld {
    pieces: [u8; 48],
    holes: [u16; 48],
}

fn pregenerate_crn_worlds(
    b0: &FastBoard,
    q0: &[u8],
    bag0: u8,
    base_seed: u64,
) -> Vec<PreGenWorld> {
    let prev_h0 = if b0.garbage_rows > 0 {
        Some((!b0.data[0] & 0x3FF).trailing_zeros() as u16)
    } else {
        None
    };
    let mut worlds = Vec::with_capacity(CRN_WORLDS);
    for w in 0..CRN_WORLDS {
        // Strictly INDEPENDENT RNG streams for pieces vs holes!
        let mut rng_p = base_seed
            .wrapping_add(((w as u64) + 1).wrapping_mul(0x9E37_79B9_7F4A_7C15))
            .wrapping_mul(6364136223846793005)
            .wrapping_add(1442695040888963407);
        let mut rng_h = (base_seed ^ 0xD6E8_FEB8_6659_FD93)
            .wrapping_add(((w as u64) + 1).wrapping_mul(0x517C_C1B7_2722_0A95))
            .wrapping_mul(6364136223846793005)
            .wrapping_add(1442695040888963407);

        let mut pieces = [0u8; 48];
        let mut bag = bag0;
        let q_copy = q0.len().min(48);
        pieces[..q_copy].copy_from_slice(&q0[..q_copy]);
        for i in q_copy..48 {
            pieces[i] = draw_from_bag(&mut bag, &mut rng_p);
        }

        let mut holes = [0u16; 48];
        let mut prev = prev_h0;
        for i in 0..48 {
            let h = FastBoard::sample_jstris_hole(prev, &mut rng_h);
            holes[i] = h;
            prev = Some(h);
        }
        worlds.push(PreGenWorld { pieces, holes });
    }
    worlds
}

/// Evaluate a forced prefix `prefix_moves` (length 1 for BC4_Step1 / MathStep1, or length `b` for MathFullPath)
/// followed by the COMMON legal `M0_ContLocal_NoR` continuation (`ai_fast`) on a strictly pre-generated CRN world.
/// Returns `(pcs_to_9l, failed_or_topout)`.
fn rollout_pregen_world(
    fst: &FastShapeTable,
    ai_fast: &mut FastAI,
    b0: &FastBoard,
    hold0: u8,
    bag0: u8,
    prefix_moves: &[GeomMove],
    world: &PreGenWorld,
) -> (usize, bool) {
    let mut b = *b0;
    let mut hold = Some(hold0);
    let mut qc = 0usize;
    let mut hc = 0usize;
    let mut live_bm = bag0;
    let mut ds_tot = 0usize;
    let mut pcs = 0usize;
    let mut u_spawned_prefix = 0usize;

    // 1. Execute forced prefix moves (1 move for Step1, or b moves for MathFullPath)
    for gm in prefix_moves {
        // Adjust norm_i upward by cumulative bottom rows spawned during prefix!
        let adj_i = gm.norm_i + (u_spawned_prefix as i16);
        let o = &fst.shapes[gm.piece as usize].orients[gm.orient_r as usize];
        if adj_i + (o.mat_rows as i16) > 20 {
            return (40, true);
        }
        let (lines, ds, _) = b.place_and_sift(o, adj_i, gm.norm_j);
        ds_tot += ds as usize;
        pcs += 1;
        let add_u = if lines == 0 {
            9usize.saturating_sub(b.garbage_rows as usize)
        } else if ds > 0 && b.garbage_rows < 3 {
            1usize
        } else {
            0usize
        };
        if add_u > 0 {
            if !push_deterministic_garbage(&mut b, &world.holes, &mut hc, add_u) {
                return (40, true);
            }
            u_spawned_prefix += add_u;
        }
        if b.rows >= 20 {
            return (40, true);
        }
        if gm.did_hold {
            hold = Some(world.pieces[qc]);
        }
        // Update live 7-bag mask for newly revealed piece at `qc + 6`
        let rev = qc + 6;
        if rev < world.pieces.len() {
            let bit = 1u8 << world.pieces[rev];
            if (live_bm & bit) != 0 {
                live_bm &= !bit;
                if live_bm == 0 { live_bm = 0x7F; }
            } else {
                live_bm = 0x7F & !bit;
            }
        }
        qc += 1;
        if ds_tot >= 9 {
            return (pcs, false);
        }
    }

    // 2. Continue to 9L using the EXACT SAME common legal continuation policy `ai_fast`
    while ds_tot < 9 && pcs < 40 && b.rows < 20 && qc + 6 <= world.pieces.len() {
        let q6 = &world.pieces[qc..qc + 6];
        let snap = fast_board_to_snapshot(&b, hold, q6);
        let ctx = GameContext {
            garbage_rows: Some(b.garbage_rows as u16),
            remaining_garbage: Some(53),
            next_bag_mask: Some(live_bm),
        };
        let res = match ai_fast.search_with_ctx(&snap, ctx) {
            Some(r) => r,
            None => return (40, true),
        };
        let fp = res.best_place;
        let fo = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
        let (lines, ds, _) = b.place_and_sift(fo, fp.norm_i, fp.norm_j);
        ds_tot += ds as usize;
        pcs += 1;
        let add_u = if lines == 0 {
            9usize.saturating_sub(b.garbage_rows as usize)
        } else if ds > 0 && b.garbage_rows < 3 {
            1usize
        } else {
            0usize
        };
        if add_u > 0 && !push_deterministic_garbage(&mut b, &world.holes, &mut hc, add_u) {
            return (40, true);
        }
        if b.rows >= 20 {
            return (40, true);
        }
        if fp.did_hold {
            hold = Some(world.pieces[qc]);
        }
        let rev = qc + 6;
        if rev < world.pieces.len() {
            let bit = 1u8 << world.pieces[rev];
            if (live_bm & bit) != 0 {
                live_bm &= !bit;
                if live_bm == 0 { live_bm = 0x7F; }
            } else {
                live_bm = 0x7F & !bit;
            }
        }
        qc += 1;
    }
    (pcs, ds_tot < 9 || b.rows >= 20)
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
    let mut next_tgt = 0usize;

    while next_tgt < TARGET_DS.len() && ds_tot < 92 && !st.is_top_out() && st.current_piece_type().is_some() && pcs < 260 {
        let snap = st.snapshot().unwrap();
        assert_eq!(snap.queue.len(), 6);
        let bm = tr.observe(snap.hold, &snap.queue);
        let g_vis = st.garbage_rows();

        if ds_tot >= TARGET_DS[next_tgt] && g_vis >= 3 {
            if let Some(h_col) = snap.hold {
                let t_w = Instant::now();
                let fb = FastBoard::from_basic_matrix(&snap.matrix, g_vis as u16);
                let cap_h = fb.rows.saturating_sub(fb.garbage_rows);
                let hold_u8 = color_to_idx(h_col) as u8;
                let mut q: Vec<u8> = snap.queue.iter().map(|&c| color_to_idx(c) as u8).collect();
                let mut k_win = q.len();
                if bm.count_ones() == 1 {
                    q.push(bm.trailing_zeros() as u8);
                    k_win += 1;
                }
                let seed_h = seed.wrapping_mul(1000003).wrapping_add(ds_tot as u64);

                // 1. BC-4 Formal Step 1
                let ctx = GameContext {
                    garbage_rows: Some(g_vis as u16),
                    remaining_garbage: Some(53),
                    next_bag_mask: Some(bm),
                };
                let t_b0 = thread_cpu_us();
                let bc4_res = ai_formal.search_with_ctx(&snap, ctx).unwrap();
                let bc4_ms = (thread_cpu_us().saturating_sub(t_b0) as f64) / 1000.0;
                let fp = bc4_res.best_place;
                let fo = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                let bc4_gm = GeomMove {
                    piece: fp.color_idx as u8,
                    did_hold: fp.did_hold,
                    orient_r: fp.tf.2 as u8,
                    norm_i: fp.norm_i,
                    norm_j: fp.norm_j,
                    cell_key: geom_cell_key(fo, fp.norm_i, fp.norm_j),
                    ds: 0,
                };

                // 2. Find Best Complete Certified `b`-Step Math Path (`d ∈ {2,3}, z ∈ {0,1,2}`)
                let (path_opt, exits_eval, math_ms) =
                    find_best_certified_path(fst, pt, sm, &fb, hold_u8, &q, bm, k_win, seed_h);

                if let Some(cp) = path_opt {
                    let b_len = cp.moves.len();
                    let same_step1 = u8::from(
                        cp.moves[0].piece == bc4_gm.piece
                            && cp.moves[0].did_hold == bc4_gm.did_hold
                            && cp.moves[0].cell_key == bc4_gm.cell_key,
                    );
                    let worlds = pregenerate_crn_worlds(&fb, &q[..6], bm, seed_h ^ 0xA5A5_5A5A);

                    let (mut sum_bc4, mut fail_bc4) = (0usize, 0usize);
                    let (mut sum_full, mut fail_full) = (0usize, 0usize);
                    let (mut sum_s1, mut fail_s1) = (0usize, 0usize);

                    for w in &worlds {
                        let (p1, f1) = rollout_pregen_world(fst, ai_fast, &fb, hold_u8, bm, &[bc4_gm], w);
                        let (p2, f2) = rollout_pregen_world(fst, ai_fast, &fb, hold_u8, bm, &cp.moves, w);
                        let (p3, f3) = rollout_pregen_world(fst, ai_fast, &fb, hold_u8, bm, &[cp.moves[0]], w);
                        sum_bc4 += p1; if f1 { fail_bc4 += 1; }
                        sum_full += p2; if f2 { fail_full += 1; }
                        sum_s1 += p3; if f3 { fail_s1 += 1; }
                    }
                    let m_bc4 = (sum_bc4 as f64) / (CRN_WORLDS as f64);
                    let m_full = (sum_full as f64) / (CRN_WORLDS as f64);
                    let m_s1 = (sum_s1 as f64) / (CRN_WORLDS as f64);

                    rows.push(format!(
                        "ROW,{},{},{},{},{},{},{},{},{},{},{:.3},{:.3},{:.3},{:.3},{:.3},{},{},{},{:.2},{:.2},{:.2}",
                        seed, ds_tot, g_vis, cap_h, k_win,
                        cp.cleared_d, b_len, cp.z_used, exits_eval, same_step1,
                        m_bc4, m_full, m_s1, m_full - m_bc4, m_full - m_s1,
                        fail_bc4, fail_full, fail_s1,
                        math_ms, bc4_ms, t_w.elapsed().as_secs_f64()
                    ));
                }
                next_tgt += 1;
            }
        }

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

    println!("HDR,seed,ds_tot,g_vis,cap_h,k_win,path_d,path_b,path_z,exits_eval,same_step1,crn_bc4_9l,crn_full_9l,crn_s1_9l,delta_full_bc4,delta_full_s1,fail_bc4,fail_full,fail_s1,math_cpu_ms,bc4_cpu_ms,wall_s");
    let mut rs = out_rows.lock().unwrap();
    rs.sort();
    for r in rs.iter() {
        println!("{}", r);
    }
}
