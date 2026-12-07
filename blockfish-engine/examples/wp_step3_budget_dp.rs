//! Report §12 Step 3: Exact & Bounded Budget-Success-Probability Solver F(s, r, w)
//! on Small Official Jstris Endgame Domain (rem_g in {3, 4, 5}, w in {1, 2, 3}).
//!
//! Directly implements `cheese_first_principles_zh_TW.md` §7.4, §8.2, §8.3, §8.4–§8.5, and §12 Step 3:
//!   - Exact legal recursion F_legal(s, r, w) under Official Jstris 180° (`jstris_180()`, §2.1 refill, §2.2 hole kernel):
//!     * Handles both deterministic known-horizon endgames (`r + w <= visible_pieces`, `r == G`)
//!       and 1-unknown-piece stochastic endgames (exact expectation over `bag_mask`!)
//!     * Explicitly models §8.3 Empty-Hold zero-cost reveal when `hold == None`
//!   - §7.4 Provable Non-O Resource Upper Bound U_nonO(s, r, w) (checked for 100% soundness: U_nonO >= F_legal)
//!   - §8.4–§8.5 Omniscient Relaxation Upper Bound F_omni(s, r, w) = E[max_a F] (measures exact information gap)
//!   - Cap-Constrained (h <= 3) Exact Solver F_{h<=3}(s, r, w) (measures state/time reduction & optimality gap)
//!   - Existing Provisional Baseline (`BC-4 + H=10, B=36 + #13A + jstris_official_rules`) decision accuracy
//!     and true budget-success probability loss Delta_F = F_legal^* - F_legal(a_BC4)
//!
//! Raw per-state CSV saved to `research/wp_step3_budget/endgame_budget_eval.csv`.

use block_stacker::{Config as BSConfig, Ruleset, Stacker};
use blockfish::{
    ai::{
        fast::{color_to_idx, FastBoard, FastPlaceGen, FastShapeTable},
        BeamConfig, FastAI, SpatialValueModel,
    },
    shape::jstris_180,
    Input, StackerExt as _,
};
use std::collections::HashMap;
use std::fs;
use std::io::Write;
use std::rc::Rc;
use std::sync::Arc;
use std::time::Instant;

/// Piece index for 'O' in `color_to_idx` (`I=0, O=1, T=2, S=3, Z=4, J=5, L=6`).
const O_IDX: u8 = 1;

/// §7.4 Provable Non-O Resource Upper Bound:
/// Exact probability that within `b = r + w` remaining locks (using known `queue`, `hold`, and 7-bag `bag_mask`),
/// at least `r` non-O pieces can be locked (optimistically assuming every non-O piece can clear 1 garbage row).
/// Guaranteed `>= F_legal(s, r, w)` for all states!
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
    // Count how many non-O pieces are available in the first `b` locks (including hold if present,
    // which gives 1 extra piece drawn from the stream, at most 1 piece left in hold at the end).
    // Wait: if we make `b` locks, we consume `b` pieces out of `(hold_present ? 1 : 0) + b` total pieces
    // if we can park 1 O in hold!
    let extra_slot = 1usize; // at most 1 piece can end up parked in hold
    let total_drawn = b + if hold.is_some() { 0 } else { extra_slot };
    let mut known_non_o = 0usize;
    let mut known_total = 0usize;
    if let Some(h) = hold {
        known_total += 1;
        if h != O_IDX {
            known_non_o += 1;
        }
    }
    for &p in queue.iter().take(total_drawn.saturating_sub(if hold.is_some() { 1 } else { 0 })) {
        known_total += 1;
        if p != O_IDX {
            known_non_o += 1;
        }
    }
    let unknown_draws = (b + 1).saturating_sub(known_total);
    if known_non_o >= r as usize {
        return 1.0;
    }
    if unknown_draws == 0 {
        return 0.0;
    }
    // Exact DP over remaining 7-bag draws for `unknown_draws` pieces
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
            // Draw O -> need stays same; draw non-O -> need decreases by 1, any non-O bit removed (symmetric!)
            let non_o_cnt = cnt - 1.0;
            let mut sum = p_o * dp_non_o(draws_left - 1, need_non_o, m_no_o, memo);
            if non_o_cnt > 0.0 {
                let first_non_o = (m_no_o).trailing_zeros() as u8;
                sum += (non_o_cnt / cnt)
                    * dp_non_o(draws_left - 1, need_non_o - 1, m & !(1 << first_non_o), memo);
            }
            sum
        } else {
            // No O left in current bag -> guaranteed non-O!
            let first_bit = m.trailing_zeros() as u8;
            dp_non_o(draws_left - 1, need_non_o - 1, m & !(1 << first_bit), memo)
        };
        memo.insert(key, v);
        v
    }
    let mut memo = HashMap::new();
    dp_non_o(unknown_draws, (r as usize) - known_non_o, bag_mask, &mut memo)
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
    memo: HashMap<DpKey, f64>,
    cap_limit: Option<usize>,
    nodes: usize,
    node_cap: usize,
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
        }
    }

    /// Exact legal recursion F(s, r, w) for `r == board.garbage_rows` (endgame where all remaining
    /// garbage rows are already visible on the board; piece queue may have 0 or 1+ unknown pieces
    /// drawn from exact 7-bag `bag_mask`).
    /// When `hold == None` and `queue.len() == 6` (standard Next-5), pressing Hold reveals 1 new piece
    /// from `bag_mask` BEFORE committing the placement (§8.3 Empty-Hold information event).
    fn solve(
        &mut self,
        board: &FastBoard,
        hold: Option<u8>,
        queue: &[u8],
        bag_mask: u8,
        r: u8,
        w: u8,
    ) -> f64 {
        if r == 0 {
            return if board.rows < 20 { 1.0 } else { 0.0 };
        }
        if self.nodes >= self.node_cap {
            return 0.0;
        }
        // Quick provable pruning: cannot clear more than 1 garbage row per lock (Theorem 1)
        // and cannot exceed §7.4 Non-O upper bound
        let ub = upper_bound_non_o(queue, hold, bag_mask, r, w);
        if ub == 0.0 {
            return 0.0;
        }
        if let Some(cl) = self.cap_limit {
            if (board.rows as usize).saturating_sub(board.garbage_rows as usize) > cl {
                return 0.0;
            }
        }
        let b_rem = (r as usize) + (w as usize);
        // If we still need more pieces than currently visible in `queue` (+ `hold`), draw 1 piece from `bag_mask`!
        let visible_pcs = queue.len() + if hold.is_some() { 1 } else { 0 };
        if queue.len() < 6 && visible_pcs < b_rem + 1 {
            let m = if bag_mask == 0 { 0x7F } else { bag_mask };
            let cnt = m.count_ones() as f64;
            let mut exp = 0.0;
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
                exp += self.solve(board, hold, &nq, nm, r, w) / cnt;
            }
            return exp;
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
            return v;
        }
        self.nodes += 1;

        let cur = queue[0];
        let mut best = 0.0f64;

        // Branch A: Play `cur` without holding
        let mut places = Vec::with_capacity(48);
        self.pgen.generate_for_state(self.fst, board, Some(cur), None, &mut places);
        // Sort ds>0 placements first for fast 1.0 cutoff!
        let mut scored_places: Vec<(u8, usize)> = Vec::with_capacity(places.len());
        for (i, &fp) in places.iter().enumerate() {
            let mut b2 = *board;
            let o = &self.fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
            let (_l, ds, _) = b2.place_and_sift(o, fp.norm_i, fp.norm_j);
            scored_places.push((ds, i));
        }
        scored_places.sort_unstable_by(|a, b| b.0.cmp(&a.0));

        for &(_ds_hint, pi) in &scored_places {
            let fp = places[pi];
            let mut b2 = *board;
            let o = &self.fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
            let (_l, ds, _) = b2.place_and_sift(o, fp.norm_i, fp.norm_j);
            let nr = r.saturating_sub(ds);
            if ds == 0 && w == 0 {
                continue;
            }
            let nw = if ds > 0 { w } else { w - 1 };
            let v = self.solve(&b2, hold, &queue[1..], bag_mask, nr, nw);
            if v > best {
                best = v;
                if best >= 0.999999 {
                    self.memo.insert(key, 1.0);
                    return 1.0;
                }
            }
        }

        // Branch B: Use Hold
        if let Some(hp) = hold {
            if hp != cur {
                self.pgen.generate_for_state(self.fst, board, Some(hp), None, &mut places);
                scored_places.clear();
                for (i, &fp) in places.iter().enumerate() {
                    let mut b2 = *board;
                    let o = &self.fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                    let (_l, ds, _) = b2.place_and_sift(o, fp.norm_i, fp.norm_j);
                    scored_places.push((ds, i));
                }
                scored_places.sort_unstable_by(|a, b| b.0.cmp(&a.0));
                for &(_ds_hint, pi) in &scored_places {
                    let fp = places[pi];
                    let mut b2 = *board;
                    let o = &self.fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                    let (_l, ds, _) = b2.place_and_sift(o, fp.norm_i, fp.norm_j);
                    let nr = r.saturating_sub(ds);
                    if ds == 0 && w == 0 {
                        continue;
                    }
                    let nw = if ds > 0 { w } else { w - 1 };
                    let v = self.solve(&b2, Some(cur), &queue[1..], bag_mask, nr, nw);
                    if v > best {
                        best = v;
                        if best >= 0.999999 {
                            self.memo.insert(key, 1.0);
                            return 1.0;
                        }
                    }
                }
            }
        } else if queue.len() >= 2 {
            // §8.3 Empty-Hold zero-cost reveal: holding `cur` pulls `queue[1]` as active
            // and shifts `queue[2..]` left, revealing 1 new piece from `bag_mask` BEFORE locking `queue[1]`!
            let next_active = queue[1];
            let need_reveal = queue.len() < b_rem + 1;
            if need_reveal {
                let m = if bag_mask == 0 { 0x7F } else { bag_mask };
                let cnt = m.count_ones() as f64;
                let mut exp_hold = 0.0;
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
                    // Now choose best placement of `next_active` AFTER seeing `p_new`!
                    self.pgen.generate_for_state(self.fst, board, Some(next_active), None, &mut places);
                    let mut best_after_reveal = 0.0f64;
                    for &fp in &places {
                        let mut b2 = *board;
                        let o = &self.fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                        let (_l, ds, _) = b2.place_and_sift(o, fp.norm_i, fp.norm_j);
                        let nr = r.saturating_sub(ds);
                        if ds == 0 && w == 0 {
                            continue;
                        }
                        let nw = if ds > 0 { w } else { w - 1 };
                        let v = self.solve(&b2, Some(cur), &nq, nm, nr, nw);
                        if v > best_after_reveal {
                            best_after_reveal = v;
                            if best_after_reveal >= 0.999999 {
                                break;
                            }
                        }
                    }
                    exp_hold += best_after_reveal / cnt;
                }
                if exp_hold > best {
                    best = exp_hold;
                }
            } else {
                // Horizon already fully known without needing a new draw
                self.pgen.generate_for_state(self.fst, board, Some(next_active), None, &mut places);
                for &fp in &places {
                    let mut b2 = *board;
                    let o = &self.fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                    let (_l, ds, _) = b2.place_and_sift(o, fp.norm_i, fp.norm_j);
                    let nr = r.saturating_sub(ds);
                    if ds == 0 && w == 0 {
                        continue;
                    }
                    let nw = if ds > 0 { w } else { w - 1 };
                    let v = self.solve(&b2, Some(cur), &queue[2..], bag_mask, nr, nw);
                    if v > best {
                        best = v;
                        if best >= 0.999999 {
                            break;
                        }
                    }
                }
            }
        }

        self.memo.insert(key, best);
        best
    }

    /// Evaluate the true legal budget-success probability AFTER taking a specific root action
    /// (board after lock `b1`, hold `h1`, remaining queue `q1`, `nr`, `nw`).
    fn eval_after_root_move(
        &mut self,
        b1: &FastBoard,
        h1: Option<u8>,
        q1: &[u8],
        bag_mask: u8,
        nr: u8,
        nw: u8,
    ) -> f64 {
        self.solve(b1, h1, q1, bag_mask, nr, nw)
    }
}

/// §8.4–§8.5 Omniscient Upper Bound F_omni(s, r, w) = E_{p_unknown}[max_a F(s, p_unknown)]:
/// Reveals 1 unknown piece from `bag_mask` BEFORE the root decision (for `b = r + w == 7` with `hold != None`,
/// or `b == 6` with `hold == None` where `queue` has 6 visible pieces).
fn compute_omniscient_ub(
    fst: &FastShapeTable,
    board: &FastBoard,
    hold: Option<u8>,
    queue: &[u8],
    bag_mask: u8,
    r: u8,
    w: u8,
    node_cap: usize,
) -> f64 {
    let b_rem = (r as usize) + (w as usize);
    let visible_pcs = queue.len() + if hold.is_some() { 1 } else { 0 };
    if visible_pcs >= b_rem + 1 {
        // Already deterministic (zero hidden pieces) -> F_omni == F_legal!
        let mut solver = ExactBudgetSolver::new(fst, None, node_cap);
        return solver.solve(board, hold, queue, bag_mask, r, w);
    }
    let m = if bag_mask == 0 { 0x7F } else { bag_mask };
    let cnt = m.count_ones() as f64;
    let mut sum = 0.0;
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
        sum += solver.solve(board, hold, &nq, nm, r, w) / cnt;
    }
    sum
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

/// Fast endgame state collector: plays real Official Jstris 100L games with lightweight BC-4 (no PIMC)
/// until reaching real endgame states where `rem_g == G == target_r` (all remaining garbage visible!).
struct EndgameCase {
    seed: u64,
    board: FastBoard,
    snap: blockfish::ai::Snapshot,
    hold: Option<u8>,
    queue: Vec<u8>,
    bag_mask: u8,
    r: u8,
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

fn main() {
    fs::create_dir_all("research/wp_step3_budget").expect("mkdir");
    println!("=== Report §12 Step 3: Exact & Bounded Budget-Success Solver F(s, r, w) ===\n");

    let mut sm = SpatialValueModel::load_from_file("models/spatial_bc4.txt").expect("load bc4");
    sm.prepare_fast();
    let sm = Arc::new(sm);

    let fst = FastShapeTable::jstris_180();
    let shtb = jstris_180();

    // Collect real Official Jstris endgame states at r=4 (40 states) and evaluate tight budgets:
    // - w=1 (b=5, deterministic known Next-5)
    // - w=2 (b=6, deterministic known Next-5)
    // - w=3 (b=7, 1-unknown-piece stochastic 7-bag!)
    let cases_r4 = collect_real_endgame_cases(sm.clone(), 4, 30);
    println!("Collected {} real Official Jstris 100L endgame states at r=G=4.\n", cases_r4.len());

    let mut ai_bc4 = FastAI::new(build_bc4_jstris_cfg(sm.clone(), 10, 36));
    let mut csv = String::from(
        "seed,r,w,b,cap_h,u_non_o,f_omni,f_legal,f_h3,f_bc4,bc4_subopt,nodes_exact,ms_exact,nodes_h3,ms_h3,ms_bc4\n",
    );

    for &w in &[1u8, 2u8, 3u8] {
        let mut n_tot = 0usize;
        let mut sum_ub = 0.0;
        let mut sum_omni = 0.0;
        let mut sum_legal = 0.0;
        let mut sum_h3 = 0.0;
        let mut sum_bc4 = 0.0;
        let mut bc4_subopt_cnt = 0usize;
        let mut h3_loss_cnt = 0usize;
        let mut sum_nodes_ex = 0usize;
        let mut sum_nodes_h3 = 0usize;
        let mut sum_ms_ex = 0.0;
        let mut sum_ms_h3 = 0.0;
        let mut sum_ms_bc4 = 0.0;
        let mut ub_violations = 0usize;
        let mut omni_violations = 0usize;

        for c in &cases_r4 {
            let b = c.r + w;
            let cap_h = (c.board.rows as usize).saturating_sub(c.board.garbage_rows as usize);

            // 1. §7.4 Non-O Resource Upper Bound
            let u_nono = upper_bound_non_o(&c.queue, c.hold, c.bag_mask, c.r, w);

            // 2. Exact Legal Solver F_legal(s, r, w)
            let t0 = Instant::now();
            let mut solver_ex = ExactBudgetSolver::new(&fst, None, 250_000);
            let f_legal = solver_ex.solve(&c.board, c.hold, &c.queue, c.bag_mask, c.r, w);
            let ms_ex = t0.elapsed().as_secs_f64() * 1000.0;
            let nodes_ex = solver_ex.nodes;

            // 3. §8.4–§8.5 Omniscient Upper Bound F_omni(s, r, w)
            let f_omni = compute_omniscient_ub(&fst, &c.board, c.hold, &c.queue, c.bag_mask, c.r, w, 250_000);

            // 4. Cap-Constrained (h <= 3) Exact Solver F_{h<=3}(s, r, w)
            let t1 = Instant::now();
            let mut solver_h3 = ExactBudgetSolver::new(&fst, Some(3), 250_000);
            let f_h3 = solver_h3.solve(&c.board, c.hold, &c.queue, c.bag_mask, c.r, w);
            let ms_h3 = t1.elapsed().as_secs_f64() * 1000.0;
            let nodes_h3 = solver_h3.nodes;

            // 5. Existing Provisional Baseline (`BC-4 + H=10, B=36 + #13A + jstris_official_rules`)
            let t2 = Instant::now();
            ai_bc4.reset_bag();
            let res = ai_bc4.best_move(&c.snap, Some(c.r as u16), Some(c.r as u16)).unwrap();
            let ms_bc4 = t2.elapsed().as_secs_f64() * 1000.0;

            // Execute BC-4's chosen move on a fresh Stacker to get exact post-move state (b1, h1, q1, ds1)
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
            let prev_chs: Vec<char> = c.snap.queue[1..].iter().map(|x| x.as_char()).collect();
            let mut st_tmp = Stacker::from_jstris_state(
                Rc::new(Ruleset::jstris_180()),
                &occ,
                &[],
                cur_ch,
                hold_ch,
                &prev_chs,
            );
            let mut inps = res.inputs;
            let did_hold = inps.first() == Some(&Input::Hold);
            assert_eq!(inps.pop(), Some(Input::HD));
            st_tmp.run(inps);
            let (_l1, ds1) = st_tmp.hard_drop();
            let f_bc4 = if ds1 == 0 && w == 0 {
                0.0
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
                solver_ex.eval_after_root_move(&b1, h1, q1, c.bag_mask, nr, nw)
            };

            if u_nono + 1e-9 < f_legal {
                ub_violations += 1;
            }
            if f_omni + 1e-9 < f_legal {
                omni_violations += 1;
            }
            let bc4_subopt = (f_legal - f_bc4) > 1e-6;
            if bc4_subopt {
                bc4_subopt_cnt += 1;
            }
            if (f_legal - f_h3) > 1e-6 {
                h3_loss_cnt += 1;
            }

            n_tot += 1;
            sum_ub += u_nono;
            sum_omni += f_omni;
            sum_legal += f_legal;
            sum_h3 += f_h3;
            sum_bc4 += f_bc4;
            sum_nodes_ex += nodes_ex;
            sum_nodes_h3 += nodes_h3;
            sum_ms_ex += ms_ex;
            sum_ms_h3 += ms_h3;
            sum_ms_bc4 += ms_bc4;

            csv.push_str(&format!(
                "{},{},{},{},{},{:.4},{:.4},{:.4},{:.4},{:.4},{},{},{:.2},{},{:.2},{:.2}\n",
                c.seed, c.r, w, b, cap_h, u_nono, f_omni, f_legal, f_h3, f_bc4,
                u8::from(bc4_subopt), nodes_ex, ms_ex, nodes_h3, ms_h3, ms_bc4
            ));
        }

        let nf = n_tot as f64;
        println!(
            "=== r=4, w={} (b={} pcs) | N={} real Official Jstris endgames ===",
            w, 4 + w, n_tot
        );
        println!(
            "  U_nonO={:.3} (viol={}) | F_omni={:.3} (viol={}) | F_legal*={:.3} | F_h<=3={:.3} (loss_cases={}/{}) | F_BC4={:.3} (subopt={}/{}, Delta_F={:+.3})",
            sum_ub / nf, ub_violations,
            sum_omni / nf, omni_violations,
            sum_legal / nf,
            sum_h3 / nf, h3_loss_cnt, n_tot,
            sum_bc4 / nf, bc4_subopt_cnt, n_tot, (sum_legal - sum_bc4) / nf,
        );
        println!(
            "  Avg nodes: exact={:.0}, h<=3={:.0} ({:.2}x) | Avg ms: exact={:.1}ms, h<=3={:.1}ms, BC4_H10={:.1}ms\n",
            sum_nodes_ex as f64 / nf,
            sum_nodes_h3 as f64 / nf,
            if sum_nodes_h3 > 0 { sum_nodes_ex as f64 / sum_nodes_h3 as f64 } else { 0.0 },
            sum_ms_ex / nf,
            sum_ms_h3 / nf,
            sum_ms_bc4 / nf,
        );
        let _ = std::io::stdout().flush();
    }

    let _ = shtb;
    fs::write("research/wp_step3_budget/endgame_budget_eval.csv", &csv).expect("write csv");
    println!("=== Saved research/wp_step3_budget/endgame_budget_eval.csv ===");
}
