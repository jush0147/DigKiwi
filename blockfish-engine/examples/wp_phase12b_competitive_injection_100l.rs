//! Phase 12B: Full 100L Paired Test of Continuous-Refill Midgame Competitive Injection
//! (`M0_ContLocal_Base` vs `M0_Plus_MathInject`).
//!
//! Fresh locked unseen seeds: `680001..=680012` (12 full 100L games).
//!
//! Key fix from Phase 12A horizon-bias diagnosis:
//! - `MathMidgameExpert` v2 focuses strictly on deep multi-line low-`z` downstacks
//!   (`d ∈ {2, 3}`, `z ∈ {0, 1, 2}`, `b = d + z <= K = 6/7`, `35 ms` CPU cap), eliminating `d=1, b=1`
//!   short-horizon blunders.
//! - Rather than replacing `BC-4` with uncalibrated scores, `MathMidgameExpert` v2 injects its
//!   top-4 distinct physically certified root moves directly into `BC-4`'s **EXACT SAME** 16-world CRN
//!   continuous-refill `root_pimc` competition via `ai.set_extra_math_roots(...)`.
//! - Measures: (1) how often Stage-1-dropped math roots WIN `root_pimc` (`injected_wins`),
//!   (2) real full-100L piece delta (`inj_pcs - base_pcs`), and (3) exact CPU overhead.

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
const SEED_BASE: u64 = 680001;
const NUM_SEEDS: usize = 12;
const MATH_CPU_LIMIT_US: u64 = 35_000; // 35 ms tight midgame budget (~1.3% of full 100L CPU)
const MATH_MAX_STATES: usize = 40_000;
const INJECT_TOP_K: usize = 4;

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
    visited: HashMap<(MidKey, u8, u8), i64>,
    root_bests: HashMap<RootMoveKey, i64>,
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
        let sc = score_midgame_exit(
            ctx.sm, board, held, ctx.q, qc, ctx.bag_mask, cleared_d, b_pcs, u_spawned, ctx.crn_seed,
        );
        let e = ctx.root_bests.entry(root_key).or_insert(i64::MAX);
        if sc < *e {
            *e = sc;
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
    if let Some(&prev_ck) = ctx.visited.get(&(mk, d_rem, z_rem)) {
        if prev_ck == (root_key.cell_key as i64) {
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
        mid_enum_dfs(
            ctx, &b2, new_held, next_qc, new_d_rem, new_z,
            cleared_d + (ds as u8), b_pcs + 1, new_u, root_key, path,
        );
        path.pop();
        if ctx.aborted {
            return;
        }
    }
}

/// Phase 12B MathMidgameExpert v2: strictly deep multi-line (`d ∈ {2, 3}`, `z ∈ {0, 1, 2}`)
/// to avoid `d=1, b=1` shallow-horizon bias, returning top-`INJECT_TOP_K` diverse root keys.
fn propose_math_roots_v2(
    fst: &FastShapeTable,
    pt: &ProdTable,
    sm: &SpatialValueModel,
    board: &FastBoard,
    hold: u8,
    q: &[u8],
    bag_mask: u8,
    k_win: usize,
    crn_seed: u64,
) -> (Vec<(u8, bool, u64)>, f64) {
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
        visited: HashMap::new(),
        root_bests: HashMap::new(),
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

    // Strictly deep multi-line specs (`d >= 2`): eliminates Phase 12A's `(d=1, b=1)` horizon blunders!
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
            let rk = RootMoveKey { piece: gm.piece, did_hold: gm.did_hold, cell_key: gm.cell_key };
            path.clear();
            path.push((*board, 0, gm));
            mid_enum_dfs(
                &mut ctx, &b2, new_held, next_qc, new_d_rem, new_z,
                ds as u8, 1, add_u, rk, &mut path,
            );
        }
    }

    let mut ranked: Vec<(RootMoveKey, i64)> = ctx.root_bests.into_iter().collect();
    ranked.sort_unstable_by_key(|x| x.1);
    let top_k: Vec<(u8, bool, u64)> = ranked
        .into_iter()
        .take(INJECT_TOP_K)
        .map(|(rk, _)| (rk.piece, rk.did_hold, rk.cell_key))
        .collect();
    let cpu_ms = (thread_cpu_us().saturating_sub(t0) as f64) / 1000.0;
    (top_k, cpu_ms)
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

fn play_100l(
    seed: u64,
    use_math_inject: bool,
    fst: &FastShapeTable,
    pt: &ProdTable,
    sm: &SpatialValueModel,
    ai: &mut FastAI,
) -> (u8, usize, usize, usize, usize, f64, f64) {
    let t0 = thread_cpu_us();
    let mut st = Stacker::new(Ruleset::jstris_180().into(), BSConfig::jstris_100l(Some(seed)));
    let mut tr = BagTracker::new();
    let mut ds_tot = 0usize;
    let mut pcs = 0usize;
    let mut math_calls = 0usize;
    let mut tot_injected = 0usize;
    let mut injected_wins = 0usize;
    let mut math_cpu_ms = 0.0f64;

    while ds_tot < 100 && !st.is_top_out() && st.current_piece_type().is_some() && pcs < 320 {
        let rem_g = 100 - ds_tot;
        let g_vis = st.garbage_rows();
        let snap = st.snapshot().unwrap();
        assert_eq!(snap.queue.len(), 6, "strict legal Next-5 violation");
        let bm = tr.observe(snap.hold, &snap.queue);

        if use_math_inject && rem_g > 9 && g_vis >= 3 {
            if let Some(h_col) = snap.hold {
                math_calls += 1;
                let fb = FastBoard::from_basic_matrix(&snap.matrix, g_vis as u16);
                let hold_u8 = color_to_idx(h_col) as u8;
                let mut q: Vec<u8> = snap.queue.iter().map(|&c| color_to_idx(c) as u8).collect();
                let mut k_win = q.len();
                if bm.count_ones() == 1 {
                    q.push(bm.trailing_zeros() as u8);
                    k_win += 1;
                }
                let crn_seed = seed.wrapping_mul(1000003).wrapping_add(pcs as u64);
                let (top_k, m_ms) = propose_math_roots_v2(fst, pt, sm, &fb, hold_u8, &q, bm, k_win, crn_seed);
                math_cpu_ms += m_ms;
                if !top_k.is_empty() {
                    ai.set_extra_math_roots(top_k);
                }
            }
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
        if use_math_inject && rem_g > 9 && g_vis >= 3 && snap.hold.is_some() {
            let (inj_cnt, inj_won) = ai.last_math_injected_stats();
            tot_injected += inj_cnt;
            if inj_won {
                injected_wins += 1;
            }
        }
        assert_eq!(mv.pop(), Some(Input::HD));
        st.run(mv);
        let (_, ds) = st.hard_drop();
        pcs += 1;
        ds_tot += ds;
    }

    let ok = u8::from(ds_tot == 100 && !st.is_top_out());
    let tot_cpu_s = (thread_cpu_us().saturating_sub(t0) as f64) / 1_000_000.0;
    (ok, pcs, math_calls, tot_injected, injected_wins, math_cpu_ms / 1000.0, tot_cpu_s)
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
                    let (b_ok, b_pcs, _, _, _, _, b_cpu_s) =
                        play_100l(sd, false, fst_ref, pt_ref, &sm_ref, &mut ai);
                    let (i_ok, i_pcs, m_calls, tot_inj, inj_wins, m_cpu_s, i_cpu_s) =
                        play_100l(sd, true, fst_ref, pt_ref, &sm_ref, &mut ai);
                    or.lock().unwrap().push(format!(
                        "ROW,{},{},{},{},{},{},{},{},{},{:.1},{:.1},{:.1},{:.1}",
                        sd, b_ok, b_pcs, i_ok, i_pcs, (i_pcs as i64) - (b_pcs as i64),
                        m_calls, tot_inj, inj_wins, m_cpu_s, b_cpu_s, i_cpu_s, t_w.elapsed().as_secs_f64()
                    ));
                }
            });
        }
    });

    println!("HDR,seed,base_ok,base_pcs,inj_ok,inj_pcs,delta_pcs,math_calls,tot_injected,injected_wins,math_cpu_s,base_cpu_s,inj_cpu_s,wall_s");
    let mut rs = out_rows.lock().unwrap();
    rs.sort();
    for r in rs.iter() {
        println!("{}", r);
    }
}
