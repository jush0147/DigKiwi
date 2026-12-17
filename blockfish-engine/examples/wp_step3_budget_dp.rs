//! Report §12 Step 3 (Corrected): Exact & Interval-Bounded Budget-Success Solver F(s, r, w)
//! on Small Official Jstris Endgame Domain (r = G = 4, w in {1, 2, 3}, b in {5, 6, 7}).
//!
//! Rigorous semantics & invariants enforced on every state:
//!   1. Strict interval bounds `(lb, ub)` on `ExactBudgetSolver::solve`:
//!      - `0.0 <= lb <= F_legal*(s, r, w) <= ub <= 1.0` ALWAYS holds.
//!      - Reaching `node_cap` returns `(0.0, U_nonO)` (NEVER false `0.0` upper bound!) and is
//!        never cached as exact (`lb < ub` explicitly flags `unknown/truncated`).
//!      - Move ordering `(ds desc, cap_h asc, cap_cells asc)` tries low-cap moves first without
//!        restricting the legal move set.
//!   2. Fresh `ExactBudgetSolver` (full node budget) for `BC-4` 1-step root-action evaluation
//!      `(lb_bc4_1step, ub_bc4_1step)` — never reuses an exhausted solver.
//!   3. Distinguishes TWO `BC-4` metrics:
//!      - `F_BC4_1step`: `BC-4` root move + exact optimal continuation (`[lb, ub]`).
//!      - `F_BC4_full`: complete `BC-4` policy played out turn-by-turn across exact 7-bag draws.
//!   4. Hard per-row invariant assertions:
//!      `lb_h3 <= ub_exact`, `lb_exact <= ub_omni`, `lb_exact <= U_nonO`,
//!      `lb_bc4_1step <= ub_exact`, `F_BC4_full <= ub_bc4_1step`.
//!
//! Raw per-state CSV saved to `research/wp_step3_budget/endgame_budget_eval.csv`.

use block_stacker::{Config as BSConfig, Ruleset, Stacker};
use blockfish::{
    ai::{
        fast::{color_to_idx, FastBoard, FastPlaceGen, FastShapeTable},
        BeamConfig, FastAI, SpatialValueModel,
    },
    Input, StackerExt as _,
};
use std::collections::HashMap;
use std::fs;
use std::io::Write;
use std::rc::Rc;
use std::sync::Arc;
use std::time::Instant;

const O_IDX: u8 = 1;

/// §7.4 Provable Non-O Resource Upper Bound (`>= F_legal*(s, r, w)`).
fn upper_bound_non_o(
    queue: &[u8],
    hold: Option<u8>,
    bag_mask: u8,
    r: u8,
    w: u8,
) -> f64 {
    if r == 0 {
        return 1.0;
    }
    let b = (r as usize) + (w as usize);
    // In `b` locks:
    // - If `hold.is_some()`: every locked piece comes from `{hold} U source[0..b]` (pool size `b + 1`).
    // - If `hold.is_none()`: on lock 1 we may hold `source[0]` and lock `source[1]`, so every locked
    //   piece comes from `source[0..(b + 1)]` (pool size `b + 1`).
    // In both cases, at most `max_q_used = b + usize::from(hold.is_none())` pieces can be drawn from
    // `queue` followed by the unknown tail governed by `bag_mask` (which starts immediately AFTER `queue`).
    let max_q_used = b + usize::from(hold.is_none());
    let mut known_non_o = 0usize;
    if let Some(h) = hold {
        if h != O_IDX {
            known_non_o += 1;
        }
    }
    for &p in queue.iter().take(max_q_used) {
        if p != O_IDX {
            known_non_o += 1;
        }
    }
    if known_non_o >= r as usize {
        return 1.0;
    }
    let unknown_draws = max_q_used.saturating_sub(queue.len());
    if unknown_draws == 0 {
        return 0.0;
    }
    fn dp_non_o(
        draws_left: usize,
        need_non_o: usize,
        mask: u8,
        memo: &mut HashMap<(usize, usize, u8), f64>,
    ) -> f64 {
        if need_non_o == 0 {
            return 1.0;
        }
        if draws_left < need_non_o {
            return 0.0;
        }
        let m = if mask == 0 { 0x7F } else { mask };
        let key = (draws_left, need_non_o, m);
        if let Some(&v) = memo.get(&key) {
            return v;
        }
        let cnt = m.count_ones() as f64;
        let has_o = (m & (1 << O_IDX)) != 0;
        let v = if has_o {
            let p_o = 1.0 / cnt;
            let m_no_o = m & !(1 << O_IDX);
            let non_o_cnt = cnt - 1.0;
            let mut sum = p_o * dp_non_o(draws_left - 1, need_non_o, m_no_o, memo);
            if non_o_cnt > 0.0 {
                let first_non_o = m_no_o.trailing_zeros() as u8;
                sum += (non_o_cnt / cnt)
                    * dp_non_o(draws_left - 1, need_non_o - 1, m & !(1 << first_non_o), memo);
            }
            sum
        } else {
            let first_bit = m.trailing_zeros() as u8;
            dp_non_o(draws_left - 1, need_non_o - 1, m & !(1 << first_bit), memo)
        };
        memo.insert(key, v);
        v
    }
    let mut memo = HashMap::new();
    dp_non_o(unknown_draws, (r as usize) - known_non_o, bag_mask, &mut memo)
}

#[inline]
fn cap_cells(b: &FastBoard) -> u16 {
    let g = b.garbage_rows as usize;
    let mut c = 0u16;
    for r in g..(b.rows as usize) {
        c += (b.data[r] & 0x3FF).count_ones() as u16;
    }
    c
}

#[derive(Clone, Eq, PartialEq, Hash)]
struct DpKey {
    board: FastBoard,
    hold: Option<u8>,
    q_tail: [u8; 8],
    q_len: u8,
    bag_mask: u8,
    r: u8,
    w: u8,
}

struct ExactBudgetSolver<'a> {
    fst: &'a FastShapeTable,
    pgen: FastPlaceGen,
    /// Only exact (`lb == ub`) entries are cached in `memo`, preventing any truncated bound pollution.
    memo: HashMap<DpKey, f64>,
    cap_limit: Option<usize>,
    nodes: usize,
    node_cap: usize,
    hit_cap: bool,
}

impl<'a> ExactBudgetSolver<'a> {
    fn new(fst: &'a FastShapeTable, cap_limit: Option<usize>, node_cap: usize) -> Self {
        Self {
            fst,
            pgen: FastPlaceGen::new(),
            memo: HashMap::with_capacity(65536),
            cap_limit,
            nodes: 0,
            node_cap,
            hit_cap: false,
        }
    }

    /// Returns provably valid `(lb, ub)` such that `0.0 <= lb <= F_legal*(s, r, w) <= ub <= 1.0`.
    /// When `lb == ub`, the result is exact. When `node_cap` is reached, returns `(0.0, u_nono)`
    /// without caching so truncation never produces false infeasibility.
    fn solve(
        &mut self,
        board: &FastBoard,
        hold: Option<u8>,
        queue: &[u8],
        bag_mask: u8,
        r: u8,
        w: u8,
    ) -> (f64, f64) {
        if r == 0 {
            return if board.rows < 20 { (1.0, 1.0) } else { (0.0, 0.0) };
        }
        let u_nono = upper_bound_non_o(queue, hold, bag_mask, r, w);
        if u_nono == 0.0 {
            return (0.0, 0.0);
        }
        if let Some(cl) = self.cap_limit {
            if (board.rows as usize).saturating_sub(board.garbage_rows as usize) > cl {
                return (0.0, 0.0);
            }
        }
        if self.nodes >= self.node_cap {
            self.hit_cap = true;
            return (0.0, u_nono);
        }

        let b_rem = (r as usize) + (w as usize);
        let visible_pcs = queue.len() + if hold.is_some() { 1 } else { 0 };
        // Chance node: reveal 1 unknown 7-bag piece when visible horizon is shorter than needed
        if queue.len() < 6 && visible_pcs < b_rem + 1 {
            let m = if bag_mask == 0 { 0x7F } else { bag_mask };
            let cnt = m.count_ones() as f64;
            let mut sum_lb = 0.0;
            let mut sum_ub = 0.0;
            let mut bits = m;
            while bits != 0 {
                let p = bits.trailing_zeros() as u8;
                bits &= bits - 1;
                let mut nq = Vec::with_capacity(queue.len() + 1);
                nq.extend_from_slice(queue);
                nq.push(p);
                let nm = {
                    let t = m & !(1 << p);
                    if t == 0 { 0x7F } else { t }
                };
                let (lb_p, ub_p) = self.solve(board, hold, &nq, nm, r, w);
                sum_lb += lb_p / cnt;
                sum_ub += ub_p / cnt;
            }
            return (sum_lb, sum_ub.min(u_nono));
        }

        let mut q_tail = [0u8; 8];
        let ql = queue.len().min(8);
        q_tail[..ql].copy_from_slice(&queue[..ql]);
        let key = DpKey {
            board: *board,
            hold,
            q_tail,
            q_len: ql as u8,
            bag_mask,
            r,
            w,
        };
        if let Some(&v) = self.memo.get(&key) {
            return (v, v);
        }
        self.nodes += 1;

        let cur = queue[0];
        let mut best_lb = 0.0f64;
        let mut best_ub = 0.0f64;

        let mut places = Vec::with_capacity(48);
        let mut ordered: Vec<(u8, usize, u16, usize)> = Vec::with_capacity(48);

        // Helper closure to score & sort legal placements: try ds>0 and low-cap moves FIRST
        // (preserves 100% of legal moves while reaching 1.0 cutoffs much faster!).
        let mut eval_piece = |solver: &mut Self, piece: u8, next_hold: Option<u8>, next_q: &[u8], best_lb: &mut f64, best_ub: &mut f64| -> bool {
            solver.pgen.generate_for_state(solver.fst, board, Some(piece), None, &mut places);
            ordered.clear();
            for (i, &fp) in places.iter().enumerate() {
                let mut b2 = *board;
                let o = &solver.fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                let (_l, ds, _) = b2.place_and_sift(o, fp.norm_i, fp.norm_j);
                if ds == 0 && w == 0 {
                    continue;
                }
                let ch = (b2.rows as usize).saturating_sub(b2.garbage_rows as usize);
                if let Some(cl) = solver.cap_limit {
                    if ch > cl {
                        continue;
                    }
                }
                ordered.push((ds, ch, cap_cells(&b2), i));
            }
            ordered.sort_unstable_by(|a, b| {
                b.0.cmp(&a.0)
                    .then_with(|| a.1.cmp(&b.1))
                    .then_with(|| a.2.cmp(&b.2))
            });
            for &(ds, _, _, pi) in &ordered {
                let fp = places[pi];
                let mut b2 = *board;
                let o = &solver.fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                b2.place_and_sift(o, fp.norm_i, fp.norm_j);
                let nr = r.saturating_sub(ds);
                let nw = if ds > 0 { w } else { w - 1 };
                let (lb, ub) = solver.solve(&b2, next_hold, next_q, bag_mask, nr, nw);
                if lb > *best_lb {
                    *best_lb = lb;
                }
                if ub > *best_ub {
                    *best_ub = ub;
                }
                if *best_lb >= 1.0 - 1e-9 {
                    *best_lb = 1.0;
                    *best_ub = 1.0;
                    return true;
                }
            }
            false
        };

        // Branch A: Play `cur` without holding
        if eval_piece(self, cur, hold, &queue[1..], &mut best_lb, &mut best_ub) {
            self.memo.insert(key, 1.0);
            return (1.0, 1.0);
        }

        // Branch B: Use Hold
        if let Some(hp) = hold {
            if hp != cur {
                if eval_piece(self, hp, Some(cur), &queue[1..], &mut best_lb, &mut best_ub) {
                    self.memo.insert(key, 1.0);
                    return (1.0, 1.0);
                }
            }
        } else if queue.len() >= 2 {
            // §8.3 Empty-Hold zero-cost reveal
            let next_active = queue[1];
            let need_reveal = queue.len() < b_rem + 1;
            if need_reveal {
                let m = if bag_mask == 0 { 0x7F } else { bag_mask };
                let cnt = m.count_ones() as f64;
                let mut exp_lb = 0.0;
                let mut exp_ub = 0.0;
                let mut bits = m;
                while bits != 0 {
                    let p_new = bits.trailing_zeros() as u8;
                    bits &= bits - 1;
                    let mut nq = Vec::with_capacity(queue.len());
                    nq.extend_from_slice(&queue[2..]);
                    nq.push(p_new);
                    let nm = {
                        let t = m & !(1 << p_new);
                        if t == 0 { 0x7F } else { t }
                    };
                    self.pgen.generate_for_state(self.fst, board, Some(next_active), None, &mut places);
                    let mut b_lb = 0.0f64;
                    let mut b_ub = 0.0f64;
                    for &fp in &places {
                        let mut b2 = *board;
                        let o = &self.fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                        let (_l, ds, _) = b2.place_and_sift(o, fp.norm_i, fp.norm_j);
                        if ds == 0 && w == 0 {
                            continue;
                        }
                        let nr = r.saturating_sub(ds);
                        let nw = if ds > 0 { w } else { w - 1 };
                        let (lb, ub) = self.solve(&b2, Some(cur), &nq, nm, nr, nw);
                        if lb > b_lb { b_lb = lb; }
                        if ub > b_ub { b_ub = ub; }
                        if b_lb >= 1.0 - 1e-9 {
                            b_lb = 1.0;
                            b_ub = 1.0;
                            break;
                        }
                    }
                    exp_lb += b_lb / cnt;
                    exp_ub += b_ub / cnt;
                }
                if exp_lb > best_lb { best_lb = exp_lb; }
                if exp_ub > best_ub { best_ub = exp_ub; }
            } else if eval_piece(self, next_active, Some(cur), &queue[2..], &mut best_lb, &mut best_ub) {
                self.memo.insert(key, 1.0);
                return (1.0, 1.0);
            }
        }

        best_ub = best_ub.min(u_nono);
        if (best_ub - best_lb).abs() <= 1e-9 {
            self.memo.insert(key, best_lb);
            (best_lb, best_lb)
        } else {
            (best_lb, best_ub)
        }
    }
}

/// §8.4–§8.5 Omniscient Upper Bound interval `(lb_omni, ub_omni)`.
fn compute_omniscient_ub(
    fst: &FastShapeTable,
    board: &FastBoard,
    hold: Option<u8>,
    queue: &[u8],
    bag_mask: u8,
    r: u8,
    w: u8,
    node_cap: usize,
) -> (f64, f64) {
    let b_rem = (r as usize) + (w as usize);
    let visible_pcs = queue.len() + if hold.is_some() { 1 } else { 0 };
    if visible_pcs >= b_rem + 1 {
        let mut solver = ExactBudgetSolver::new(fst, None, node_cap);
        return solver.solve(board, hold, queue, bag_mask, r, w);
    }
    let m = if bag_mask == 0 { 0x7F } else { bag_mask };
    let cnt = m.count_ones() as f64;
    let mut sum_lb = 0.0;
    let mut sum_ub = 0.0;
    let mut bits = m;
    while bits != 0 {
        let p = bits.trailing_zeros() as u8;
        bits &= bits - 1;
        let mut nq = Vec::with_capacity(queue.len() + 1);
        nq.extend_from_slice(queue);
        nq.push(p);
        let nm = {
            let t = m & !(1 << p);
            if t == 0 { 0x7F } else { t }
        };
        let mut solver = ExactBudgetSolver::new(fst, None, node_cap);
        let (lb, ub) = solver.solve(board, hold, &nq, nm, r, w);
        sum_lb += lb / cnt;
        sum_ub += ub / cnt;
    }
    (sum_lb, sum_ub)
}

fn build_bc4_jstris_cfg(sm: Arc<SpatialValueModel>, h: usize, b: usize) -> BeamConfig {
    let mut c = BeamConfig::default();
    c.spatial_model = Some(sm);
    c.rollout_top_k = 0;
    c.beam_width = 80;
    c.max_per_root = 16;
    c.bag_det_extend = true;
    c.endgame_solver = true;
    c.simulate_cheese_spawn = true;
    c.jstris_official_rules = true;
    c.root_pimc_prescreen_worlds = 0;
    c.root_pimc_roots = 32;
    c.root_pimc_fine_roots = 10;
    c.root_pimc_worlds = 16;
    c.root_pimc_horizon = h;
    c.root_pimc_width = b;
    c.root_pimc_margin = 500;
    c.root_pimc_weight_pct = 100;
    c.root_pimc_cvar_pct = 25;
    c.exact_mlp_bound = true;
    c
}

#[derive(Clone)]
struct EndgameCase {
    seed: u64,
    board: FastBoard,
    snap: blockfish::ai::Snapshot,
    hold: Option<u8>,
    queue: Vec<u8>,
    bag_mask: u8,
    r: u8,
}

fn make_stacker_from_case(c: &EndgameCase, extra_pieces: &[char]) -> Stacker {
    let mut occ = Vec::new();
    for row in 0..c.board.rows {
        for col in 0..10u16 {
            if (c.board.data[row as usize] & (1 << col)) != 0 {
                let ch = if row < c.board.garbage_rows { 'G' } else { 'T' };
                occ.push(((row as u16, col), ch));
            }
        }
    }
    let cur_ch = c.snap.queue[0].as_char();
    let hold_ch = c.snap.hold.map(|x| x.as_char());
    let mut prev_chs: Vec<char> = c.snap.queue[1..].iter().map(|x| x.as_char()).collect();
    prev_chs.extend_from_slice(extra_pieces);
    Stacker::from_jstris_state(
        Rc::new(Ruleset::jstris_180()),
        &occ,
        &[],
        cur_ch,
        hold_ch,
        &prev_chs,
    )
}

/// Complete `BC-4` policy evaluation starting AFTER executing root move `root_inps`
/// (avoiding redundant root `BC-4` search across identical root states).
fn eval_bc4_full_after_root(
    ai: &mut FastAI,
    c: &EndgameCase,
    root_inps: &[Input],
    b_limit: usize,
    extra_pieces: &[char],
) -> f64 {
    let mut st = make_stacker_from_case(c, extra_pieces);
    let mut inps = root_inps.to_vec();
    if inps.pop() != Some(Input::HD) {
        return 0.0;
    }
    st.run(inps);
    let (_l0, ds0) = st.hard_drop();
    let mut rem = (c.r as usize).saturating_sub(ds0);
    let mut used = 1usize;
    ai.reset_bag();
    while rem > 0 && used < b_limit && st.current_piece_type().is_some() {
        let mut snap = match st.snapshot() {
            Some(s) => s,
            None => break,
        };
        if snap.queue.len() > 6 {
            snap.queue.truncate(6);
        }
        let res = match ai.best_move(&snap, Some(rem as u16), Some(rem as u16)) {
            Some(r) => r,
            None => break,
        };
        let mut inps = res.inputs;
        if inps.pop() != Some(Input::HD) {
            break;
        }
        st.run(inps);
        let (_l, ds) = st.hard_drop();
        used += 1;
        rem = rem.saturating_sub(ds);
    }
    if rem == 0 && !st.is_top_out() { 1.0 } else { 0.0 }
}

/// Exact expectation of complete `BC-4` policy success probability over `bag_mask`.
fn eval_bc4_full(ai: &mut FastAI, c: &EndgameCase, root_inps: &[Input], w: u8) -> f64 {
    let b_limit = (c.r + w) as usize;
    let visible_pcs = c.queue.len() + if c.hold.is_some() { 1 } else { 0 };
    if visible_pcs >= b_limit + 1 {
        return eval_bc4_full_after_root(ai, c, root_inps, b_limit, &[]);
    }
    const CHARS: [char; 7] = ['I', 'O', 'T', 'S', 'Z', 'J', 'L'];
    let m = if c.bag_mask == 0 { 0x7F } else { c.bag_mask };
    let cnt = m.count_ones() as f64;
    let mut sum = 0.0;
    let mut bits = m;
    while bits != 0 {
        let p = bits.trailing_zeros() as usize;
        bits &= bits - 1;
        sum += eval_bc4_full_after_root(ai, c, root_inps, b_limit, &[CHARS[p]]) / cnt;
    }
    sum
}

fn collect_real_endgame_cases(
    sm: Arc<SpatialValueModel>,
    target_r: u8,
    n_cases: usize,
) -> Vec<EndgameCase> {
    let rules = Rc::new(Ruleset::jstris_180());
    let mut fast_cfg = BeamConfig::default();
    fast_cfg.spatial_model = Some(sm);
    fast_cfg.beam_width = 40;
    fast_cfg.max_per_root = 10;
    fast_cfg.simulate_cheese_spawn = true;
    fast_cfg.jstris_official_rules = true;
    fast_cfg.endgame_solver = false;
    fast_cfg.root_pimc_worlds = 0;
    fast_cfg.rollout_top_k = 0;

    let mut out = Vec::with_capacity(n_cases);
    let mut seed = 330_001u64;
    while out.len() < n_cases && seed < 330_200 {
        let mut st = Stacker::new(rules.clone(), BSConfig::jstris_100l(Some(seed)));
        let mut ai = FastAI::new(fast_cfg.clone());
        let mut tracker = blockfish::ai::BagTracker::new();
        let mut ds_tot = 0usize;
        let mut pcs = 0usize;
        while ds_tot < 100 && st.current_piece_type().is_some() && pcs < 320 {
            let snap = match st.snapshot() {
                Some(s) => s,
                None => break,
            };
            let mask = tracker.observe(snap.hold, &snap.queue);
            let g = st.garbage_rows() as u16;
            let rem_g = 100usize.saturating_sub(ds_tot) as u16;
            if rem_g == target_r as u16 && g == target_r as u16 {
                let fb = FastBoard::from_basic_matrix(&snap.matrix, g);
                let q: Vec<u8> = snap.queue.iter().map(|&c| color_to_idx(c) as u8).collect();
                let h = snap.hold.map(|c| color_to_idx(c) as u8);
                out.push(EndgameCase {
                    seed,
                    board: fb,
                    snap,
                    hold: h,
                    queue: q,
                    bag_mask: mask,
                    r: target_r,
                });
                break;
            }
            let res = match ai.best_move(&snap, Some(g), Some(rem_g)) {
                Some(r) => r,
                None => break,
            };
            let mut inps = res.inputs;
            if inps.pop() != Some(Input::HD) {
                break;
            }
            st.run(inps);
            let (_l, ds) = st.hard_drop();
            pcs += 1;
            ds_tot += ds;
        }
        seed += 1;
    }
    out
}

#[derive(Clone)]
struct RowOut {
    seed: u64,
    r: u8,
    w: u8,
    b: u8,
    cap_h: usize,
    u_nono: f64,
    lb_omni: f64,
    ub_omni: f64,
    lb_exact: f64,
    ub_exact: f64,
    exact_trunc: bool,
    lb_h3: f64,
    ub_h3: f64,
    lb_bc4_1step: f64,
    ub_bc4_1step: f64,
    f_bc4_full: f64,
    nodes_ex: usize,
    ms_ex: f64,
    nodes_h3: usize,
    ms_h3: f64,
    ms_bc4: f64,
}

fn main() {
    // Regression assertions for upper_bound_non_o (including independent review counterexample):
    // 1. r=1, w=0, b=1, hold=O, queue=[I,T,S,Z,J,L], bag_mask={O} -> I is immediately playable => 1.0
    assert_eq!(upper_bound_non_o(&[0, 2, 3, 4, 5, 6], Some(O_IDX), 1 << O_IDX, 1, 0), 1.0);
    // 2. r=1, w=0, b=1, hold=O, queue=[O, I], bag_mask={I} -> only {O, O} reachable in 1 lock => 0.0
    assert_eq!(upper_bound_non_o(&[O_IDX, 0], Some(O_IDX), 1 << 0, 1, 0), 0.0);
    // 3. r=1, w=0, b=1, hold=None, queue=[O, I], bag_mask={O} -> can hold O and lock I => 1.0
    assert_eq!(upper_bound_non_o(&[O_IDX, 0], None, 1 << O_IDX, 1, 0), 1.0);
    // 4. r=1, w=1, b=2, hold=O, queue=[O], bag_mask={O, I} -> 1 unknown draw from {O, I} => 0.5
    assert!((upper_bound_non_o(&[O_IDX], Some(O_IDX), (1 << O_IDX) | (1 << 0), 1, 1) - 0.5).abs() < 1e-12);

    fs::create_dir_all("research/wp_step3_budget").expect("mkdir");
    println!("=== Report §12 Step 3 (Corrected Interval-Bounded + Fixed Non-O Bound): Exact F(s, r, w) vs BC-4 ===\n");

    let mut sm = SpatialValueModel::load_from_file("models/spatial_bc4.txt").expect("load bc4");
    sm.prepare_fast();
    let sm = Arc::new(sm);

    let cases_r4 = collect_real_endgame_cases(sm.clone(), 4, 30);
    println!("Collected {} real Official Jstris 100L endgame states at r=G=4.\n", cases_r4.len());
    let _ = std::io::stdout().flush();

    let node_cap_ex = 500_000usize;
    let node_cap_omni = 400_000usize;
    let node_cap_h3 = 500_000usize;
    let mut csv = String::from(
        "seed,r,w,b,cap_h,u_non_o,lb_omni,ub_omni,lb_exact,ub_exact,exact_trunc,lb_h3,ub_h3,lb_bc4_1step,ub_bc4_1step,f_bc4_full,nodes_exact,ms_exact,nodes_h3,ms_h3,ms_bc4\n",
    );

    for &w in &[1u8, 2u8, 3u8] {
        // Run 30 cases in parallel across 4 threads for fast execution
        let chunks: Vec<Vec<EndgameCase>> = cases_r4
            .chunks((cases_r4.len() + 3) / 4)
            .map(|ch| ch.to_vec())
            .collect();

        let mut rows: Vec<RowOut> = std::thread::scope(|s| {
            let handles: Vec<_> = chunks
                .into_iter()
                .map(|chunk| {
                    let sm = sm.clone();
                    s.spawn(move || {
                        let fst = FastShapeTable::jstris_180();
                        let mut ai_bc4 = FastAI::new(build_bc4_jstris_cfg(sm, 10, 36));
                        let mut local = Vec::with_capacity(chunk.len());
                        for c in &chunk {
                            let b = c.r + w;
                            let cap_h = (c.board.rows as usize).saturating_sub(c.board.garbage_rows as usize);
                            let u_nono = upper_bound_non_o(&c.queue, c.hold, c.bag_mask, c.r, w);

                            // 1. Unrestricted Exact / Interval-Bounded Solver
                            let t0 = Instant::now();
                            let mut solver_ex = ExactBudgetSolver::new(&fst, None, node_cap_ex);
                            let (lb_exact, ub_exact) =
                                solver_ex.solve(&c.board, c.hold, &c.queue, c.bag_mask, c.r, w);
                            let ms_ex = t0.elapsed().as_secs_f64() * 1000.0;
                            let nodes_ex = solver_ex.nodes;
                            let exact_trunc = (ub_exact - lb_exact) > 1e-6;

                            // 2. Omniscient Upper Bound
                            let (lb_omni, ub_omni) = compute_omniscient_ub(
                                &fst, &c.board, c.hold, &c.queue, c.bag_mask, c.r, w, node_cap_omni,
                            );

                            // 3. Cap-Constrained (h <= 3) Exact / Interval-Bounded Solver
                            let t1 = Instant::now();
                            let mut solver_h3 = ExactBudgetSolver::new(&fst, Some(3), node_cap_h3);
                            let (lb_h3, ub_h3) =
                                solver_h3.solve(&c.board, c.hold, &c.queue, c.bag_mask, c.r, w);
                            let ms_h3 = t1.elapsed().as_secs_f64() * 1000.0;
                            let nodes_h3 = solver_h3.nodes;

                            // 4. BC-4 root move + exact optimal continuation (FRESH solver!)
                            let t2 = Instant::now();
                            ai_bc4.reset_bag();
                            let res = ai_bc4
                                .best_move(&c.snap, Some(c.r as u16), Some(c.r as u16))
                                .unwrap();
                            let ms_bc4 = t2.elapsed().as_secs_f64() * 1000.0;
                            let root_inps = res.inputs;

                            let mut st_tmp = make_stacker_from_case(c, &[]);
                            let mut inps = root_inps.clone();
                            let did_hold = inps.first() == Some(&Input::Hold);
                            assert_eq!(inps.pop(), Some(Input::HD));
                            st_tmp.run(inps);
                            let (_l1, ds1) = st_tmp.hard_drop();
                            let (lb_bc4_1step, ub_bc4_1step) = if ds1 == 0 && w == 0 {
                                (0.0, 0.0)
                            } else {
                                let nr = c.r.saturating_sub(ds1 as u8);
                                let nw = if ds1 > 0 { w } else { w - 1 };
                                let snap1 = st_tmp.snapshot();
                                let b1 = match &snap1 {
                                    Some(s1) => FastBoard::from_basic_matrix(&s1.matrix, nr as u16),
                                    None => FastBoard::empty(),
                                };
                                let (h1, q1_start) = if c.hold.is_some() {
                                    if did_hold { (Some(c.queue[0]), 1usize) } else { (c.hold, 1usize) }
                                } else if did_hold {
                                    (Some(c.queue[0]), 2usize)
                                } else {
                                    (None, 1usize)
                                };
                                let q1 = &c.queue[q1_start.min(c.queue.len())..];
                                let mut fresh_eval = ExactBudgetSolver::new(&fst, None, node_cap_ex);
                                fresh_eval.solve(&b1, h1, q1, c.bag_mask, nr, nw)
                            };

                            // 5. Complete BC-4 policy played out across exact 7-bag draws
                            let f_bc4_full = eval_bc4_full(&mut ai_bc4, c, &root_inps, w);

                            // Hard soundness invariant assertions!
                            assert!(lb_exact <= ub_exact + 1e-9, "seed={} lb_exact>ub_exact", c.seed);
                            assert!(lb_h3 <= ub_h3 + 1e-9, "seed={} lb_h3>ub_h3", c.seed);
                            assert!(lb_h3 <= ub_exact + 1e-9, "seed={} CONTRADICTION lb_h3({}) > ub_exact({})!", c.seed, lb_h3, ub_exact);
                            assert!(lb_exact <= ub_omni + 1e-9, "seed={} lb_exact>ub_omni", c.seed);
                            assert!(lb_exact <= u_nono + 1e-9, "seed={} lb_exact>u_nono", c.seed);
                            assert!(lb_bc4_1step <= ub_exact + 1e-9, "seed={} lb_bc4_1step>ub_exact", c.seed);
                            assert!(f_bc4_full <= ub_bc4_1step + 1e-9, "seed={} f_bc4_full({}) > ub_bc4_1step({})", c.seed, f_bc4_full, ub_bc4_1step);

                            local.push(RowOut {
                                seed: c.seed,
                                r: c.r,
                                w,
                                b,
                                cap_h,
                                u_nono,
                                lb_omni,
                                ub_omni,
                                lb_exact,
                                ub_exact,
                                exact_trunc,
                                lb_h3,
                                ub_h3,
                                lb_bc4_1step,
                                ub_bc4_1step,
                                f_bc4_full,
                                nodes_ex,
                                ms_ex,
                                nodes_h3,
                                ms_h3,
                                ms_bc4,
                            });
                        }
                        local
                    })
                })
                .collect();
            handles.into_iter().flat_map(|h| h.join().unwrap()).collect()
        });

        rows.sort_by_key(|x| x.seed);
        let n = rows.len() as f64;
        let trunc_cnt = rows.iter().filter(|x| x.exact_trunc).count();
        let mean_ub_nono = rows.iter().map(|x| x.u_nono).sum::<f64>() / n;
        let mean_lb_omni = rows.iter().map(|x| x.lb_omni).sum::<f64>() / n;
        let mean_ub_omni = rows.iter().map(|x| x.ub_omni).sum::<f64>() / n;
        let mean_lb_ex = rows.iter().map(|x| x.lb_exact).sum::<f64>() / n;
        let mean_ub_ex = rows.iter().map(|x| x.ub_exact).sum::<f64>() / n;
        let mean_lb_h3 = rows.iter().map(|x| x.lb_h3).sum::<f64>() / n;
        let mean_ub_h3 = rows.iter().map(|x| x.ub_h3).sum::<f64>() / n;
        let mean_lb_bc4_1 = rows.iter().map(|x| x.lb_bc4_1step).sum::<f64>() / n;
        let mean_ub_bc4_1 = rows.iter().map(|x| x.ub_bc4_1step).sum::<f64>() / n;
        let mean_bc4_full = rows.iter().map(|x| x.f_bc4_full).sum::<f64>() / n;

        // Provably suboptimal counts (strictly `ub_cand < lb_exact - 1e-6`)
        let prov_subopt_1step = rows.iter().filter(|x| x.ub_bc4_1step < x.lb_exact - 1e-6).count();
        let prov_subopt_full = rows.iter().filter(|x| x.f_bc4_full < x.lb_exact - 1e-6).count();
        let prov_loss_h3 = rows.iter().filter(|x| x.ub_h3 < x.lb_exact - 1e-6).count();

        let avg_nodes_ex = rows.iter().map(|x| x.nodes_ex as f64).sum::<f64>() / n;
        let avg_nodes_h3 = rows.iter().map(|x| x.nodes_h3 as f64).sum::<f64>() / n;
        let avg_ms_ex = rows.iter().map(|x| x.ms_ex).sum::<f64>() / n;
        let avg_ms_h3 = rows.iter().map(|x| x.ms_h3).sum::<f64>() / n;
        let avg_ms_bc4 = rows.iter().map(|x| x.ms_bc4).sum::<f64>() / n;

        println!("=== r=4, w={} (b={} pcs) | N={} real Official Jstris endgames (0 contradictions!) ===", w, 4 + w, rows.len());
        println!(
            "  U_nonO={:.3} | F_omni=[{:.3}, {:.3}] | F_legal*=[{:.3}, {:.3}] (trunc={}/{}) | F_h<=3=[{:.3}, {:.3}] (prov_loss={}/{})",
            mean_ub_nono, mean_lb_omni, mean_ub_omni, mean_lb_ex, mean_ub_ex, trunc_cnt, rows.len(),
            mean_lb_h3, mean_ub_h3, prov_loss_h3, rows.len()
        );
        println!(
            "  BC4_1step=[{:.3}, {:.3}] (prov_subopt={}/{}) | BC4_full={:.3} (prov_subopt={}/{}, Delta_lb={:+.3})",
            mean_lb_bc4_1, mean_ub_bc4_1, prov_subopt_1step, rows.len(),
            mean_bc4_full, prov_subopt_full, rows.len(), mean_lb_ex - mean_bc4_full
        );
        println!(
            "  Avg nodes: exact={:.0}, h<=3={:.0} ({:.2}x) | Avg ms: exact={:.1}ms, h<=3={:.1}ms, BC4_H10={:.1}ms\n",
            avg_nodes_ex, avg_nodes_h3,
            if avg_nodes_h3 > 0.0 { avg_nodes_ex / avg_nodes_h3 } else { 0.0 },
            avg_ms_ex, avg_ms_h3, avg_ms_bc4
        );
        let _ = std::io::stdout().flush();

        for x in &rows {
            csv.push_str(&format!(
                "{},{},{},{},{},{:.4},{:.4},{:.4},{:.4},{:.4},{},{:.4},{:.4},{:.4},{:.4},{:.4},{},{:.2},{},{:.2},{:.2}\n",
                x.seed, x.r, x.w, x.b, x.cap_h, x.u_nono,
                x.lb_omni, x.ub_omni, x.lb_exact, x.ub_exact, u8::from(x.exact_trunc),
                x.lb_h3, x.ub_h3, x.lb_bc4_1step, x.ub_bc4_1step, x.f_bc4_full,
                x.nodes_ex, x.ms_ex, x.nodes_h3, x.ms_h3, x.ms_bc4
            ));
        }
    }

    fs::write("research/wp_step3_budget/endgame_budget_eval.csv", &csv).expect("write csv");
    println!("=== Saved corrected research/wp_step3_budget/endgame_budget_eval.csv ===");
}
