//! Report §12 Step 3 (Upstream `r > G` Hidden-Hole Regime):
//! Exact & Interval-Bounded Legal Budget-Success Solver F(s, r=4, G=3, w) vs BC-4
//!
//! Isolates the cleanest hidden-garbage-hole regime in Official Jstris 100L:
//!   - Real Official Jstris 180° states where `r = 4, G = 3` (`unspawned = 1` hidden garbage hole!).
//!   - Budgets `w in {1, 2}` (`b in {5, 6}` pieces): all pieces are legally known (`cur + Next-5`),
//!     so the ONLY hidden uncertainty is the 1 unspawned garbage hole `h_new`!
//!   - Exact 9-branch expectation over Official Jstris §2.2 rounded hole transition kernel
//!     `P(h_new | h_bot)` (`q_0=q_9=1/18, q_1..8=1/9`, rejecting `h_bot`), revealed ONLY when
//!     Official Jstris §2.1 actually spawns the row (`l==0` or `ds>0 && G<3`).
//!
//! Compares with strict `[lb, ub]` interval semantics & hard soundness assertions (0 contradictions):
//!   1. `F_omni`: Omniscient upper bound (hole `h_new` known before move 1) -> measures pure hole information gap
//!   2. `F_legal*`: Exact legal optimal budget-success probability (hole revealed only upon §2.1 spawn)
//!   3. `BC4_1step`: `BC-4 + H=10, B=36 + #13A + jstris_official_rules` root move + exact legal optimal continuation (fresh solver)
//!   4. `BC4_full`: Complete `BC-4` policy played out across all 9 exact §2.2 `h_new` realizations
//!
//! Raw per-state CSV saved to `research/wp_step3_hidden_hole/hidden_hole_r4g3_eval.csv`.

use block_stacker::{Config as BSConfig, Ruleset, Stacker};
use blockfish::{
    ai::{
        fast::{color_to_idx, FastBoard, FastPlaceGen, FastShapeTable, EMPTY_ROW},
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

/// Exact Official Jstris §2.2 transition distribution `P(h_new | h_bot)` (9 nonzero outcomes).
fn jstris_hole_dist(h_bot: u8) -> [(u8, f64); 9] {
    let mut out = [(0u8, 0.0f64); 9];
    let mut total = 0.0f64;
    let mut k = 0usize;
    for h in 0..10u8 {
        if h == h_bot {
            continue;
        }
        let w = if h == 0 || h == 9 { 1.0 } else { 2.0 };
        out[k] = (h, w);
        total += w;
        k += 1;
    }
    for entry in &mut out {
        entry.1 /= total;
    }
    out
}

#[inline]
fn bottom_hole(b: &FastBoard) -> u8 {
    if b.garbage_rows == 0 {
        return 10;
    }
    let h = (!b.data[0] & 0x3FF).trailing_zeros() as u8;
    if h < 10 { h } else { 10 }
}

/// Push 1 concrete garbage row with hole `hole` onto bottom of `FastBoard`. Returns `false` on overflow.
#[inline]
fn push_one_garbage(b: &mut FastBoard, hole: u8) -> bool {
    let old_rows = b.rows as usize;
    if old_rows + 1 >= 20 {
        return false;
    }
    for r in (0..old_rows).rev() {
        b.data[r + 1] = b.data[r];
    }
    b.data[0] = EMPTY_ROW | (0x3FF & !(1u16 << hole));
    b.rows = (old_rows + 1) as u8;
    b.garbage_rows += 1;
    true
}

/// Official Jstris §2.1 refill count when at most 1 unspawned row remains.
#[inline]
fn jstris_refill_count(g_after: u8, rem_after: u8, lines: u8, ds: u8) -> u8 {
    let unsp = rem_after.saturating_sub(g_after);
    if unsp == 0 {
        return 0;
    }
    if lines == 0 {
        9u8.saturating_sub(g_after).min(unsp)
    } else if ds == 0 {
        0
    } else if g_after < 3 {
        1
    } else {
        0
    }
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
struct HiddenDpKey {
    board: FastBoard,
    hold: Option<u8>,
    q_tail: [u8; 8],
    q_len: u8,
    bag_mask: u8,
    r: u8,
    w: u8,
    fixed_hole: u8, // 10 = hidden (legal), 0..10 = omniscient known hole
}

struct ExactHiddenHoleSolver<'a> {
    fst: &'a FastShapeTable,
    pgen: FastPlaceGen,
    memo: HashMap<HiddenDpKey, f64>,
    nodes: usize,
    node_cap: usize,
}

impl<'a> ExactHiddenHoleSolver<'a> {
    fn new(fst: &'a FastShapeTable, node_cap: usize) -> Self {
        Self {
            fst,
            pgen: FastPlaceGen::new(),
            memo: HashMap::with_capacity(65536),
            nodes: 0,
            node_cap,
        }
    }

    /// Strict interval `(lb, ub)` with `0.0 <= lb <= F*(s, r, w) <= ub <= 1.0`.
    /// `fixed_hole == None` => legal hidden-hole recursion (chance node over 9 §2.2 holes upon §2.1 spawn).
    /// `fixed_hole == Some(h)` => omniscient subproblem where the 1 unspawned hole is known to be `h`.
    fn solve(
        &mut self,
        board: &FastBoard,
        hold: Option<u8>,
        queue: &[u8],
        bag_mask: u8,
        r: u8,
        w: u8,
        fixed_hole: Option<u8>,
    ) -> (f64, f64) {
        if r == 0 {
            return if board.rows < 20 { (1.0, 1.0) } else { (0.0, 0.0) };
        }
        if self.nodes >= self.node_cap {
            return (0.0, 1.0);
        }
        let b_rem = (r as usize) + (w as usize);
        let visible_pcs = queue.len() + if hold.is_some() { 1 } else { 0 };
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
                let (lb_p, ub_p) = self.solve(board, hold, &nq, nm, r, w, fixed_hole);
                sum_lb += lb_p / cnt;
                sum_ub += ub_p / cnt;
            }
            return (sum_lb, sum_ub);
        }

        let mut q_tail = [0u8; 8];
        let ql = queue.len().min(8);
        q_tail[..ql].copy_from_slice(&queue[..ql]);
        let key = HiddenDpKey {
            board: *board,
            hold,
            q_tail,
            q_len: ql as u8,
            bag_mask,
            r,
            w,
            fixed_hole: fixed_hole.unwrap_or(10),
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

        let mut eval_after_lock = |solver: &mut Self,
                                   b2: FastBoard,
                                   lines: u8,
                                   ds: u8,
                                   next_hold: Option<u8>,
                                   next_q: &[u8]|
         -> (f64, f64) {
            let nr = r.saturating_sub(ds);
            if nr == 0 {
                return if b2.rows < 20 { (1.0, 1.0) } else { (0.0, 0.0) };
            }
            let nw = if ds > 0 { w } else { w - 1 };
            let num_spawn = jstris_refill_count(b2.garbage_rows, nr, lines, ds);
            if num_spawn == 0 {
                return solver.solve(&b2, next_hold, next_q, bag_mask, nr, nw, fixed_hole);
            }
            debug_assert_eq!(num_spawn, 1, "r=4,G=3 has at most 1 unspawned garbage row");
            if let Some(fh) = fixed_hole {
                let mut b3 = b2;
                if !push_one_garbage(&mut b3, fh) {
                    return (0.0, 0.0);
                }
                return solver.solve(&b3, next_hold, next_q, bag_mask, nr, nw, None);
            }
            // Legal chance node over the 9 possible §2.2 hole columns!
            let h_bot = bottom_hole(&b2);
            let dist = jstris_hole_dist(h_bot);
            let mut sum_lb = 0.0;
            let mut sum_ub = 0.0;
            for &(h_new, prob) in &dist {
                let mut b3 = b2;
                if !push_one_garbage(&mut b3, h_new) {
                    continue;
                }
                let (lb_h, ub_h) = solver.solve(&b3, next_hold, next_q, bag_mask, nr, nw, None);
                sum_lb += prob * lb_h;
                sum_ub += prob * ub_h;
            }
            (sum_lb, sum_ub)
        };

        let mut eval_piece = |solver: &mut Self,
                              piece: u8,
                              next_hold: Option<u8>,
                              next_q: &[u8],
                              best_lb: &mut f64,
                              best_ub: &mut f64|
         -> bool {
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
                ordered.push((ds, ch, cap_cells(&b2), i));
            }
            ordered.sort_unstable_by(|a, b| {
                b.0.cmp(&a.0)
                    .then_with(|| a.1.cmp(&b.1))
                    .then_with(|| a.2.cmp(&b.2))
            });
            for &(_, _, _, pi) in &ordered {
                let fp = places[pi];
                let mut b2 = *board;
                let o = &solver.fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                let (lines, ds, _) = b2.place_and_sift(o, fp.norm_i, fp.norm_j);
                let (lb, ub) = eval_after_lock(solver, b2, lines, ds, next_hold, next_q);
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

        // Branch A: Play `cur`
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
            let next_active = queue[1];
            let need_reveal = queue.len() < b_rem + 1;
            if !need_reveal {
                if eval_piece(self, next_active, Some(cur), &queue[2..], &mut best_lb, &mut best_ub) {
                    self.memo.insert(key, 1.0);
                    return (1.0, 1.0);
                }
            } else {
                // §8.3 Empty-Hold zero-cost reveal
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
                        let (lines, ds, _) = b2.place_and_sift(o, fp.norm_i, fp.norm_j);
                        if ds == 0 && w == 0 {
                            continue;
                        }
                        let nr = r.saturating_sub(ds);
                        let nw = if ds > 0 { w } else { w - 1 };
                        let num_spawn = jstris_refill_count(b2.garbage_rows, nr, lines, ds);
                        let (lb, ub) = if num_spawn == 0 {
                            self.solve(&b2, Some(cur), &nq, nm, nr, nw, fixed_hole)
                        } else if let Some(fh) = fixed_hole {
                            let mut b3 = b2;
                            if push_one_garbage(&mut b3, fh) {
                                self.solve(&b3, Some(cur), &nq, nm, nr, nw, None)
                            } else {
                                (0.0, 0.0)
                            }
                        } else {
                            let h_bot = bottom_hole(&b2);
                            let dist = jstris_hole_dist(h_bot);
                            let mut sl = 0.0;
                            let mut su = 0.0;
                            for &(h_new, prob) in &dist {
                                let mut b3 = b2;
                                if push_one_garbage(&mut b3, h_new) {
                                    let (lh, uh) = self.solve(&b3, Some(cur), &nq, nm, nr, nw, None);
                                    sl += prob * lh;
                                    su += prob * uh;
                                }
                            }
                            (sl, su)
                        };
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
            }
        }

        if (best_ub - best_lb).abs() <= 1e-9 {
            self.memo.insert(key, best_lb);
            (best_lb, best_lb)
        } else {
            (best_lb, best_ub)
        }
    }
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
struct HiddenHoleCase {
    seed: u64,
    board: FastBoard,
    snap: blockfish::ai::Snapshot,
    hold: Option<u8>,
    queue: Vec<u8>,
    bag_mask: u8,
}

fn make_stacker_from_case(c: &HiddenHoleCase) -> Stacker {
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
    Stacker::from_jstris_state(
        Rc::new(Ruleset::jstris_180()),
        &occ,
        &[],
        cur_ch,
        hold_ch,
        &prev_chs,
    )
}

/// Complete `BC-4` policy evaluation across all 9 exact §2.2 `h_new` realizations.
fn eval_bc4_full_hidden(
    ai: &mut FastAI,
    c: &HiddenHoleCase,
    root_inps: &[Input],
    b_limit: usize,
) -> f64 {
    let h_bot = bottom_hole(&c.board);
    let dist = jstris_hole_dist(h_bot);
    let mut total_prob = 0.0;

    for &(h_new, prob) in &dist {
        let mut st = make_stacker_from_case(c);
        let mut rem = 4usize;
        let mut spawned_hidden = false;
        let mut used = 0usize;

        // Execute move 1 (`root_inps`)
        let mut inps = root_inps.to_vec();
        if inps.pop() != Some(Input::HD) {
            continue;
        }
        st.run(inps);
        let (l0, ds0) = st.hard_drop();
        used += 1;
        rem = rem.saturating_sub(ds0);
        if !spawned_hidden && rem > 0 {
            let g_now = st.garbage_rows() as u8;
            if jstris_refill_count(g_now, rem as u8, l0 as u8, ds0 as u8) > 0 {
                st.push_garbage_line(h_new as u16);
                spawned_hidden = true;
            }
        }

        ai.reset_bag();
        while rem > 0 && used < b_limit && st.current_piece_type().is_some() && !st.is_top_out() {
            let mut snap = match st.snapshot() {
                Some(s) => s,
                None => break,
            };
            if snap.queue.len() > 6 {
                snap.queue.truncate(6);
            }
            let g_now = st.garbage_rows() as u16;
            let res = match ai.best_move(&snap, Some(g_now), Some(rem as u16)) {
                Some(r) => r,
                None => break,
            };
            let mut mv = res.inputs;
            if mv.pop() != Some(Input::HD) {
                break;
            }
            st.run(mv);
            let (l, ds) = st.hard_drop();
            used += 1;
            rem = rem.saturating_sub(ds);
            if !spawned_hidden && rem > 0 {
                let g_after = st.garbage_rows() as u8;
                if jstris_refill_count(g_after, rem as u8, l as u8, ds as u8) > 0 {
                    st.push_garbage_line(h_new as u16);
                    spawned_hidden = true;
                }
            }
        }
        if rem == 0 && !st.is_top_out() {
            total_prob += prob;
        }
    }
    total_prob
}

/// Collect real Official Jstris 100L states with `G == 3` and `unspawned >= 1` using `BC-4`
/// (with `#13A exact_mlp_bound=true`, `jstris_official_rules=true`, `Ruleset::jstris_180()`).
fn collect_r4g3_cases(sm: Arc<SpatialValueModel>, seed_start: u64, n_cases: usize) -> Vec<HiddenHoleCase> {
    let rules = Rc::new(Ruleset::jstris_180());
    let mut cfg = BeamConfig::default();
    cfg.spatial_model = Some(sm);
    cfg.beam_width = 60;
    cfg.max_per_root = 12;
    cfg.simulate_cheese_spawn = true;
    cfg.jstris_official_rules = true;
    cfg.exact_mlp_bound = true;
    cfg.endgame_solver = false;
    cfg.root_pimc_worlds = 0;
    cfg.rollout_top_k = 0;

    let mut out = Vec::with_capacity(n_cases);
    let mut seed = seed_start;
    let max_seed = seed_start + 400;
    while out.len() < n_cases && seed < max_seed {
        let mut st = Stacker::new(rules.clone(), BSConfig::jstris_100l(Some(seed)));
        let mut ai = FastAI::new(cfg.clone());
        let mut tracker = blockfish::ai::BagTracker::new();
        let mut ds_tot = 0usize;
        let mut pcs = 0usize;
        while ds_tot < 100 && st.current_piece_type().is_some() && pcs < 160 {
            let snap = match st.snapshot() {
                Some(s) => s,
                None => break,
            };
            let mask = tracker.observe(snap.hold, &snap.queue);
            let g = st.garbage_rows() as u16;
            let rem_g = 100usize.saturating_sub(ds_tot) as u16;
            if g == 3 && rem_g > 3 && pcs >= 10 {
                let fb = FastBoard::from_basic_matrix(&snap.matrix, g);
                let q: Vec<u8> = snap.queue.iter().map(|&c| color_to_idx(c) as u8).collect();
                let h = snap.hold.map(|c| color_to_idx(c) as u8);
                if h.is_some() {
                    out.push(HiddenHoleCase {
                        seed,
                        board: fb,
                        snap,
                        hold: h,
                        queue: q,
                        bag_mask: mask,
                    });
                    break;
                }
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
    w: u8,
    b: u8,
    cap_h: usize,
    lb_omni: f64,
    ub_omni: f64,
    lb_legal: f64,
    ub_legal: f64,
    legal_trunc: bool,
    lb_bc4_1step: f64,
    ub_bc4_1step: f64,
    f_bc4_full: f64,
    nodes_legal: usize,
    ms_legal: f64,
    ms_bc4: f64,
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let seed_start: u64 = args.get(0).and_then(|s| s.parse().ok()).unwrap_or(340_001);
    let n_cases: usize = args.get(1).and_then(|s| s.parse().ok()).unwrap_or(4);
    let threads: usize = args.get(2).and_then(|s| s.parse().ok()).unwrap_or(4).max(1);

    println!(
        "=== Report §12 Step 3 (Upstream r=4, G=3, 1 Hidden Garbage Hole): seed_start={} n_cases={} threads={} ===",
        seed_start, n_cases, threads
    );

    let mut sm = SpatialValueModel::load_from_file("models/spatial_bc4.txt").expect("load bc4");
    sm.prepare_fast();
    let sm = Arc::new(sm);

    let cases = collect_r4g3_cases(sm.clone(), seed_start, n_cases);
    println!("Collected {} real BC-4 Official Jstris 100L states at G=3 (evaluated as r=4, G=3).", cases.len());
    let _ = std::io::stdout().flush();

    let node_cap = 1_500_000usize;
    let mut csv = String::from(
        "seed,r,g,w,b,cap_h,lb_omni,ub_omni,lb_legal,ub_legal,legal_trunc,lb_bc4_1step,ub_bc4_1step,f_bc4_full,nodes_legal,ms_legal,ms_bc4\n",
    );

    for &w in &[1u8, 2u8] {
        let chunk_sz = (cases.len() + threads - 1) / threads;
        let chunks: Vec<Vec<HiddenHoleCase>> = cases
            .chunks(chunk_sz.max(1))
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
                            let b = 4 + w;
                            let cap_h = (c.board.rows as usize).saturating_sub(c.board.garbage_rows as usize);

                            // 1. Exact Legal Hidden-Hole Solver
                            let t0 = Instant::now();
                            let mut solver = ExactHiddenHoleSolver::new(&fst, node_cap);
                            let (lb_legal, ub_legal) =
                                solver.solve(&c.board, c.hold, &c.queue, c.bag_mask, 4, w, None);
                            let ms_legal = t0.elapsed().as_secs_f64() * 1000.0;
                            let nodes_legal = solver.nodes;
                            let legal_trunc = (ub_legal - lb_legal) > 1e-6;

                            // 2. Omniscient Hole Upper Bound (average over 9 §2.2 fixed_hole subproblems)
                            let h_bot = bottom_hole(&c.board);
                            let dist = jstris_hole_dist(h_bot);
                            let mut lb_omni = 0.0;
                            let mut ub_omni = 0.0;
                            for &(h_new, prob) in &dist {
                                let mut os = ExactHiddenHoleSolver::new(&fst, node_cap);
                                let (lh, uh) = os.solve(&c.board, c.hold, &c.queue, c.bag_mask, 4, w, Some(h_new));
                                lb_omni += prob * lh;
                                ub_omni += prob * uh;
                            }

                            // 3. BC-4 root move + fresh exact legal continuation (`BC4_1step`)
                            let t1 = Instant::now();
                            ai_bc4.reset_bag();
                            let res = ai_bc4.best_move(&c.snap, Some(3), Some(4)).unwrap();
                            let ms_bc4 = t1.elapsed().as_secs_f64() * 1000.0;
                            let root_inps = res.inputs;

                            let mut st_tmp = make_stacker_from_case(c);
                            let mut inps = root_inps.clone();
                            let did_hold = inps.first() == Some(&Input::Hold);
                            assert_eq!(inps.pop(), Some(Input::HD));
                            st_tmp.run(inps);
                            let (l1, ds1) = st_tmp.hard_drop();
                            let (lb_bc4_1step, ub_bc4_1step) = if ds1 == 0 && w == 0 {
                                (0.0, 0.0)
                            } else {
                                let nr = 4u8.saturating_sub(ds1 as u8);
                                let nw = if ds1 > 0 { w } else { w - 1 };
                                let g1 = st_tmp.garbage_rows() as u8;
                                let snap1 = st_tmp.snapshot();
                                let b1 = match &snap1 {
                                    Some(s1) => FastBoard::from_basic_matrix(&s1.matrix, g1 as u16),
                                    None => FastBoard::empty(),
                                };
                                let (h1, q1_start) = if did_hold {
                                    (Some(c.queue[0]), 1usize)
                                } else {
                                    (c.hold, 1usize)
                                };
                                let q1 = &c.queue[q1_start.min(c.queue.len())..];
                                let num_spawn = jstris_refill_count(g1, nr, l1 as u8, ds1 as u8);
                                if num_spawn == 0 {
                                    let mut fs1 = ExactHiddenHoleSolver::new(&fst, node_cap);
                                    fs1.solve(&b1, h1, q1, c.bag_mask, nr, nw, None)
                                } else {
                                    let hb1 = bottom_hole(&b1);
                                    let d1 = jstris_hole_dist(hb1);
                                    let mut sl = 0.0;
                                    let mut su = 0.0;
                                    for &(h_new, prob) in &d1 {
                                        let mut b3 = b1;
                                        if push_one_garbage(&mut b3, h_new) {
                                            let mut fs1 = ExactHiddenHoleSolver::new(&fst, node_cap);
                                            let (lh, uh) = fs1.solve(&b3, h1, q1, c.bag_mask, nr, nw, None);
                                            sl += prob * lh;
                                            su += prob * uh;
                                        }
                                    }
                                    (sl, su)
                                }
                            };

                            // 4. Complete BC-4 policy across all 9 §2.2 hole realizations
                            let f_bc4_full = eval_bc4_full_hidden(&mut ai_bc4, c, &root_inps, b as usize);

                            // Hard soundness assertions (0 contradictions!)
                            assert!(lb_legal <= ub_legal + 1e-9, "seed={} lb_legal>ub_legal", c.seed);
                            assert!(lb_legal <= ub_omni + 1e-9, "seed={} lb_legal({})>ub_omni({})", c.seed, lb_legal, ub_omni);
                            assert!(lb_bc4_1step <= ub_legal + 1e-9, "seed={} lb_bc4_1step({})>ub_legal({})", c.seed, lb_bc4_1step, ub_legal);
                            assert!(f_bc4_full <= ub_bc4_1step + 1e-9, "seed={} f_bc4_full({})>ub_bc4_1step({})", c.seed, f_bc4_full, ub_bc4_1step);

                            local.push(RowOut {
                                seed: c.seed,
                                w,
                                b,
                                cap_h,
                                lb_omni,
                                ub_omni,
                                lb_legal,
                                ub_legal,
                                legal_trunc,
                                lb_bc4_1step,
                                ub_bc4_1step,
                                f_bc4_full,
                                nodes_legal,
                                ms_legal,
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
        let trunc_cnt = rows.iter().filter(|x| x.legal_trunc).count();
        let m_lb_omni = rows.iter().map(|x| x.lb_omni).sum::<f64>() / n;
        let m_ub_omni = rows.iter().map(|x| x.ub_omni).sum::<f64>() / n;
        let m_lb_leg = rows.iter().map(|x| x.lb_legal).sum::<f64>() / n;
        let m_ub_leg = rows.iter().map(|x| x.ub_legal).sum::<f64>() / n;
        let m_lb_b1 = rows.iter().map(|x| x.lb_bc4_1step).sum::<f64>() / n;
        let m_ub_b1 = rows.iter().map(|x| x.ub_bc4_1step).sum::<f64>() / n;
        let m_bfull = rows.iter().map(|x| x.f_bc4_full).sum::<f64>() / n;

        let prov_subopt_1 = rows.iter().filter(|x| x.ub_bc4_1step < x.lb_legal - 1e-6).count();
        let prov_subopt_full = rows.iter().filter(|x| x.f_bc4_full < x.lb_legal - 1e-6).count();
        let prov_info_gap_cases = rows.iter().filter(|x| x.lb_omni > x.ub_legal + 1e-6).count();

        let avg_nodes = rows.iter().map(|x| x.nodes_legal as f64).sum::<f64>() / n;
        let avg_ms_leg = rows.iter().map(|x| x.ms_legal).sum::<f64>() / n;
        let avg_ms_bc4 = rows.iter().map(|x| x.ms_bc4).sum::<f64>() / n;

        println!("=== r=4, G=3 (1 hidden hole), w={} (b={} pcs) | N={} real states (0 contradictions!) ===", w, 4 + w, rows.len());
        println!(
            "  F_omni=[{:.3}, {:.3}] | F_legal*=[{:.3}, {:.3}] (trunc={}/{}, prov_info_gap={}/{})",
            m_lb_omni, m_ub_omni, m_lb_leg, m_ub_leg, trunc_cnt, rows.len(), prov_info_gap_cases, rows.len()
        );
        println!(
            "  BC4_1step=[{:.3}, {:.3}] (prov_subopt={}/{}, Delta_lb={:+.3}) | BC4_full={:.3} (prov_subopt={}/{}, Delta_lb={:+.3})",
            m_lb_b1, m_ub_b1, prov_subopt_1, rows.len(), m_lb_leg - m_ub_b1,
            m_bfull, prov_subopt_full, rows.len(), m_lb_leg - m_bfull
        );
        println!(
            "  Avg nodes_legal={:.0} | Avg ms: legal={:.1}ms, BC4_H10={:.1}ms\n",
            avg_nodes, avg_ms_leg, avg_ms_bc4
        );
        let _ = std::io::stdout().flush();

        for x in &rows {
            let line = format!(
                "{},4,3,{},{},{},{:.4},{:.4},{:.4},{:.4},{},{:.4},{:.4},{:.4},{},{:.2},{:.2}",
                x.seed, x.w, x.b, x.cap_h,
                x.lb_omni, x.ub_omni, x.lb_legal, x.ub_legal, u8::from(x.legal_trunc),
                x.lb_bc4_1step, x.ub_bc4_1step, x.f_bc4_full,
                x.nodes_legal, x.ms_legal, x.ms_bc4
            );
            println!("ROW,{}", line);
            csv.push_str(&line);
            csv.push('\n');
        }
        let _ = std::io::stdout().flush();
    }

    let _ = fs::create_dir_all("research/wp_step3_hidden_hole");
    let _ = fs::write("research/wp_step3_hidden_hole/hidden_hole_r4g3_eval.csv", &csv);
}
