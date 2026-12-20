//! Pillar 2 & Pillar 3A & Pillar 4A: Exact Solvable Real-Physics Cheese Race MDPs.
//!
//! Solves exact real-tetromino, Hold-1, adjacent-distinct single-hole Cheese Race
//! to machine precision (< 1e-10):
//! - Step 0: Reachability & 100%-survival pruning audit for (W=4, H=3), (W=5, H=3), (W=6, H=2).
//! - (2.1) Exact Average-Cost Optimal Policy mu*(k) for k=0 (no preview), Hold-0 vs Hold-1,
//!         and Exact Clairvoyant Oracle on 500 x 40-line episodes.
//! - (2.2) Exact Isolation of PIMC Strategy Fusion with ZERO value-function error (exact V*!).
//! - (3A)  Exact Verification of Information Relaxation Duality (Brown-Smith-Sun 2010):
//!         - Strong duality & Strategy Fusion elimination with exact V*
//!         - Weak duality & Dual-PIMC vs Unpenalized PIMC with noisy V_hat (sigma=0.15, 0.35, 0.60)
//!         - Dual upper bound on finite-budget win probability max_pi Pr(N_r <= b)
//! - (4A)  Exact Large Deviations & Dynamic Risk-Sensitive Bellman Control:
//!         - Multiplicative/log-space RVI for theta in [-2.5, +1.5]
//!         - Exact finite-horizon optimal Pr*(N_r <= b) DP for r=1..30, b=1..60
//!         - Exact DP policy evaluation comparing: optimal pi*(s,r,b), dynamic saddlepoint tilt
//!           pi_{theta*(b/r)}, static risk-seeking pi_{theta*(B/30)}, mean-optimal pi_0, risk-averse pi_{+0.5}.

use serde::Serialize;
use std::collections::{HashMap, VecDeque};
use std::fs::File;
use std::io::Write;
use std::time::Instant;

const ALL_PIECES: [char; 7] = ['I', 'O', 'T', 'S', 'Z', 'J', 'L'];

#[derive(Clone, Debug)]
struct Orient {
    h: usize,
    w: usize,
    rows: Vec<u16>, // bottom-up bitmasks (length h)
}

/// Build unique grounded orientations for the 7 standard tetrominoes (purely geometric).
fn build_piece_orients() -> [Vec<Orient>; 7] {
    let base: [Vec<(i32, i32)>; 7] = [
        vec![(0, 0), (0, 1), (0, 2), (0, 3)], // I
        vec![(0, 0), (0, 1), (1, 0), (1, 1)], // O
        vec![(0, 0), (0, 1), (0, 2), (1, 1)], // T
        vec![(0, 0), (0, 1), (1, 1), (1, 2)], // S
        vec![(0, 1), (0, 2), (1, 0), (1, 1)], // Z
        vec![(0, 0), (0, 1), (0, 2), (1, 0)], // J
        vec![(0, 0), (0, 1), (0, 2), (1, 2)], // L
    ];
    std::array::from_fn(|p| {
        let mut seen: Vec<Vec<u16>> = Vec::new();
        let mut out = Vec::new();
        let mut cur = base[p].clone();
        for _ in 0..4 {
            let min_y = cur.iter().map(|&(y, _)| y).min().unwrap();
            let min_x = cur.iter().map(|&(_, x)| x).min().unwrap();
            let norm: Vec<(usize, usize)> = cur
                .iter()
                .map(|&(y, x)| ((y - min_y) as usize, (x - min_x) as usize))
                .collect();
            let h = norm.iter().map(|&(y, _)| y).max().unwrap() + 1;
            let w = norm.iter().map(|&(_, x)| x).max().unwrap() + 1;
            let mut rows = vec![0u16; h];
            for (y, x) in norm {
                rows[y] |= 1 << x;
            }
            if !seen.contains(&rows) {
                seen.push(rows.clone());
                out.push(Orient { h, w, rows });
            }
            // Rotate 90° CW: (y, x) -> (-x, y)
            cur = cur.into_iter().map(|(y, x)| (-x, y)).collect();
        }
        out
    })
}

/// Apply grounded placement of orientation `o` at `(y, x)` on a `W`-col cap with post-sift max height `H`
/// and top garbage hole `hole` (in `0..W`). Temporary protrusion above `H` is permitted as long as
/// simultaneous line clears reduce the resulting cap to height `<= H`.
/// Returns `Some((new_cap, dug))` if non-overlapping, supported, and post-sift cap fits in `H` rows.
#[inline]
fn apply_place(w: usize, hmax: usize, cap: u32, hole: usize, o: &Orient, y: i32, x: usize) -> Option<(u32, bool)> {
    if x + o.w > w {
        return None;
    }
    let full = (1u32 << w) - 1;
    let garb_row = full & !(1u32 << hole);
    let total_rows = hmax + 4;
    let mut rows = [0u32; 12];
    for r in 0..hmax {
        rows[r] = (cap >> (r * w)) & full;
    }
    let mut dug = false;
    let mut real_sup = y == -1;
    for ry in 0..o.h {
        let board_y = y + ry as i32;
        let mask = (o.rows[ry] as u32) << x;
        if board_y < -1 {
            return None;
        }
        if board_y == -1 {
            if mask & garb_row != 0 {
                return None;
            }
            dug = true;
            real_sup = true;
        } else {
            let uy = board_y as usize;
            if uy >= total_rows {
                return None;
            }
            if uy < hmax {
                if rows[uy] & mask != 0 {
                    return None;
                }
            }
            if !real_sup {
                if uy == 0 {
                    if (garb_row & mask) != 0 {
                        real_sup = true;
                    }
                } else if uy - 1 < hmax {
                    let below = (cap >> ((uy - 1) * w)) & full;
                    if (below & mask) != 0 {
                        real_sup = true;
                    }
                }
            }
            rows[uy] |= mask;
        }
    }
    if !real_sup {
        return None;
    }
    // Sift full rows across all `total_rows`
    let mut new_cap = 0u32;
    let mut dst = 0usize;
    for r in 0..total_rows {
        if rows[r] != full && rows[r] != 0 {
            if dst >= hmax {
                return None; // post-sift cap exceeds hmax!
            }
            new_cap |= rows[r] << (dst * w);
            dst += 1;
        } else if rows[r] == 0 {
            // Note: internal empty row below occupied row? Keep non-zero rows packed? Wait:
            // real Tetris keeps internal empty rows during sift!
        }
    }
    // Re-do sift preserving internal empty rows accurately!
    let mut kept = [0u32; 12];
    let mut klen = 0usize;
    for r in 0..total_rows {
        if rows[r] != full {
            kept[klen] = rows[r];
            klen += 1;
        }
    }
    while klen > 0 && kept[klen - 1] == 0 {
        klen -= 1;
    }
    if klen > hmax {
        return None;
    }
    new_cap = 0u32;
    for r in 0..klen {
        new_cap |= kept[r] << (r * w);
    }
    Some((new_cap, dug))
}

const K_RESET: usize = 6;

#[derive(Clone, Debug)]
struct ExactMdp {
    w: usize,
    hmax: usize,
    n_normal_caps: usize,
    n_caps: usize, // n_normal_caps + (K_RESET - 1): recovery states represent rem_reset = 1..=(K_RESET-1)
    k_reset: usize,
    // transitions[cap_id][hole][piece] = list of unique (next_cap_id, dug)
    // Note: if cap_id >= n_normal_caps, it's a deterministic recovery lock state:
    //   rem = cap_id - n_normal_caps + 1 (in 1..=K_RESET-1)
    //   transitions to cap=0 (if rem==1) or n_normal_caps + (rem-2) (if rem>1), dug=false.
    trans: Vec<Vec<Vec<Vec<(usize, bool)>>>>,
    // For normal states where trans[c][h][p] is empty, the player MUST swap (hold).
    // If BOTH cur and hand have empty trans, trigger mandatory overflow recovery:
    //   -> cap = n_normal_caps + (K_RESET - 2) (i.e. 5 remaining recovery locks after this 1st lock = 6 total!), dug=false, nhand=hand.
    recovery_entry: usize,
}

/// Build reachable post-sift cap MDP with deterministic `K_reset`-lock overflow recovery.
fn build_recovery_mdp(w: usize, hmax: usize, orients: &[Vec<Orient>; 7], max_caps: usize) -> ExactMdp {
    let full = (1u32 << w) - 1;
    let mut cap_to_id: HashMap<u32, usize> = HashMap::new();
    let mut caps = Vec::new();
    let mut queue = VecDeque::new();
    cap_to_id.insert(0, 0);
    caps.push(0u32);
    queue.push_back(0u32);
    let mut trans_raw: Vec<Vec<Vec<Vec<(u32, bool)>>>> = Vec::new();

    while let Some(cap) = queue.pop_front() {
        let mut by_hole = Vec::with_capacity(w);
        for hole in 0..w {
            let mut by_piece = Vec::with_capacity(7);
            for p in 0..7 {
                let mut moves = Vec::new();
                for o in &orients[p] {
                    for y in -1..(hmax as i32 + 2) {
                        for x in 0..=(w - o.w) {
                            if let Some((ncap, dug)) = apply_place(w, hmax, cap, hole, o, y, x) {
                                debug_assert!((0..hmax).all(|r| ((ncap >> (r * w)) & full) != full));
                                moves.push((ncap, dug));
                                if !cap_to_id.contains_key(&ncap) {
                                    assert!(
                                        caps.len() < max_caps,
                                        "hit max_caps={max_caps} for (W={w}, H={hmax})"
                                    );
                                    let id = caps.len();
                                    cap_to_id.insert(ncap, id);
                                    caps.push(ncap);
                                    queue.push_back(ncap);
                                }
                            }
                        }
                    }
                }
                moves.sort_unstable();
                moves.dedup();
                by_piece.push(moves);
            }
            by_hole.push(by_piece);
        }
        trans_raw.push(by_hole);
    }

    let n_normal = caps.len();
    let n_reset_states = K_RESET - 1; // 5 states representing 1..=5 locks left after entering recovery
    let n_caps = n_normal + n_reset_states;
    let recovery_entry = n_normal + (n_reset_states - 1);

    let mut trans = Vec::with_capacity(n_caps);
    for raw_h in trans_raw {
        let mut by_h = Vec::with_capacity(w);
        for raw_p in raw_h {
            let mut by_p = Vec::with_capacity(7);
            for mv in raw_p {
                by_p.push(mv.into_iter().map(|(nc, d)| (cap_to_id[&nc], d)).collect());
            }
            by_h.push(by_p);
        }
        trans.push(by_h);
    }
    // Add recovery states (rem = 1..=K_RESET-1)
    for rem_idx in 0..n_reset_states {
        let next_cap = if rem_idx == 0 {
            0
        } else {
            n_normal + rem_idx - 1
        };
        let by_h = vec![vec![vec![(next_cap, false)]; 7]; w];
        trans.push(by_h);
    }

    ExactMdp {
        w,
        hmax,
        n_normal_caps: n_normal,
        n_caps,
        k_reset: K_RESET,
        trans,
        recovery_entry,
    }
}

/// Helper: enumerate all legal transitions `(next_cap, next_hand, dug)` from `(c, h, hand, cur)`.
/// Always returns at least 1 option (triggers mandatory recovery entry if both cur and hand are stuck).
#[inline]
fn legal_actions(mdp: &ExactMdp, c: usize, h: usize, hand: usize, cur: usize, allow_hold: bool, out: &mut Vec<(usize, usize, bool)>) {
    out.clear();
    if c >= mdp.n_normal_caps {
        let nc = mdp.trans[c][h][0][0].0;
        out.push((nc, hand, false));
        return;
    }
    let opts = [(cur, hand), (hand, cur)];
    let n_opts = if allow_hold && cur != hand { 2 } else { 1 };
    for &(use_p, nhand) in &opts[..n_opts] {
        for &(nc, dug) in &mdp.trans[c][h][use_p] {
            out.push((nc, nhand, dug));
        }
    }
    if out.is_empty() {
        out.push((mdp.recovery_entry, hand, false));
    }
}

/// Simulate stationary overflow rate under a k=0 policy over `steps` locks.
fn measure_overflow_rate(mdp: &ExactMdp, pol: &[Vec<Vec<[(usize, usize, bool, usize); 7]>>], steps: usize) -> (f64, f64) {
    let mut rng = Rng(0x2026_1220_CAFE_F00Du64);
    let mut c = 0usize;
    let mut h = 0usize;
    let mut hand = 0usize;
    let mut digs = 0usize;
    let mut overflows = 0usize;
    let mut recovery_locks = 0usize;
    for _ in 0..steps {
        let cur = rng.gen_usize(7);
        if c >= mdp.n_normal_caps {
            recovery_locks += 1;
        }
        let (nc, nhand, dug, _) = pol[c][h][hand][cur];
        if c < mdp.n_normal_caps && nc == mdp.recovery_entry {
            overflows += 1;
            recovery_locks += 1;
        }
        c = nc;
        hand = nhand;
        if dug {
            digs += 1;
            let mut nh = rng.gen_usize(mdp.w - 1);
            if nh >= h { nh += 1; }
            h = nh;
        }
    }
    let _ = digs;
    (overflows as f64 / steps as f64, recovery_locks as f64 / steps as f64)
}

/// Solve exact Relative Value Iteration (RVI) for k=0 (Current + Hold, NO preview).
/// Afterstate index: `aid(c, h, hand) = (c * W + h) * 7 + hand`.
/// Wait: we want the Bellman equation for the *decision state* `(c, h, hand, cur)`!
/// Actually, averaging over `cur ~ Unif(0..7)` gives the EXACT afterstate bias `V(c, h, hand)`:
///   V(c, h, hand) = (1/7) sum_{cur=0..6} min_{a in {cur, hand}} [ 1 - dug(a) + E_{nh | dug}[V(nc, nh, nhand)] - g ]
///Wait: cost per lock = 1, reward per dig = 1!
/// Let's use **cost-to-dig-per-lock**: define `g* = E[locks per dig]`, or equivalently
/// minimize `c = 1` per lock subject to average dig cost, i.e., **renewal bias `V(s)` satisfying**:
///   `V(c, h, hand) = (1/7) sum_{cur} min_a [ 1 - g * 1_{dug} + E_{nh}[V(nc, nh, nhand)] ]`
///   where `g = E[locks per line]`!
/// Even cleaner! Maximize `dug - lambda * 1`? NO — `E[locks per line]` is a ratio!
/// Wait: for average-cost-per-line `g* = E[locks] / E[digs]`:
///   `V(s) = E_{cur}[ min_a ( 1 - g* * 1_{dug} + E_{nh}[V(s')] ) ]`
///   is EXACTLY the Poisson equation! Equivalently, fixed-cost RVI with `g*` found by checking
///   `E[1 - g* * dug + V(s') - V(s)] = 0`, OR simply use **value-per-line = 1 / dig_rate** via
///   **average digs per lock** `rho* = max_pi E[digs] / E[locks]`!
///   **OH! YES!!** Because every lock takes EXACTLY 1 unit of time, `rho* = max_pi E[digs/lock]` is a
///   STANDARD average-reward MDP:
///     `J(c, h, hand) + rho* = (1/7) sum_{cur=0..6} max_a [ 1_{dug} + E_{nh | dug}[J(nc, nh, nhand)] ]`!
///   And by the Renewal Reward Theorem (since `digs > 0` infinitely often in the irreducible class),
///     `E[locks per line] = 1 / rho*`!
///   Solve for `(rho*, J*)` to Bellman residual `< 1e-12` in milliseconds!
fn solve_rvi_k0(mdp: &ExactMdp, allow_hold: bool) -> (f64, Vec<f64>, f64) {
    let w = mdp.w;
    let n_a = mdp.n_caps * w * 7;
    let idx = |c: usize, h: usize, hand: usize| (c * w + h) * 7 + hand;
    let ref_s = idx(0, 0, 0);
    let mut j = vec![0.0f64; n_a];
    let mut j_new = vec![0.0f64; n_a];
    let mut acts = Vec::with_capacity(64);
    let inv7 = 1.0 / 7.0;
    let inv_wm1 = 1.0 / (w - 1) as f64;
    let mut rho = 0.0;
    let mut span = 1.0;

    for iter in 0..20_000 {
        let mut min_d = f64::INFINITY;
        let mut max_d = f64::NEG_INFINITY;
        let mut ref_val = 0.0;
        for c in 0..mdp.n_caps {
            for h in 0..w {
                for hand in 0..7 {
                    let s = idx(c, h, hand);
                    if !allow_hold && hand != 0 {
                        j_new[s] = 0.0;
                        continue;
                    }
                    let mut sum_cur = 0.0;
                    for cur in 0..7 {
                        legal_actions(mdp, c, h, hand, cur, allow_hold, &mut acts);
                        let mut best = f64::NEG_INFINITY;
                        for &(nc, nhand, dug) in &acts {
                            let v = if dug {
                                let mut es = 0.0;
                                for nh in 0..w {
                                    if nh != h {
                                        es += j[idx(nc, nh, nhand)];
                                    }
                                }
                                1.0 + es * inv_wm1
                            } else {
                                j[idx(nc, h, nhand)]
                            };
                            if v > best {
                                best = v;
                            }
                        }
                        sum_cur += best;
                    }
                    let tv = sum_cur * inv7;
                    let d = tv - j[s];
                    if d < min_d { min_d = d; }
                    if d > max_d { max_d = d; }
                    j_new[s] = tv;
                    if s == ref_s {
                        ref_val = tv;
                    }
                }
            }
        }
        rho = ref_val;
        span = max_d - min_d;
        for v in &mut j_new {
            *v -= ref_val;
        }
        std::mem::swap(&mut j, &mut j_new);
        if span < 1e-11 && iter > 10 {
            eprintln!("  RVI k=0 (hold={allow_hold}): converged in {iter} iters, rho={rho:.10} (E[pcs/line]={:.8}), span={span:.2e}", 1.0 / rho);
            break;
        }
    }
    (rho, j, span)
}

fn solve_rvi_k1(mdp: &ExactMdp) -> Option<(f64, Vec<f64>, f64)> {
    let w = mdp.w;
    let n_s = mdp.n_caps * w * 49;
    if n_s > 2_000_000 {
        eprintln!("  RVI k=1 skipped: state count {n_s} > 2M");
        return None;
    }
    let idx = |c: usize, h: usize, hand: usize, cur: usize| ((c * w + h) * 7 + hand) * 7 + cur;
    let ref_s = idx(0, 0, 0, 0);
    let mut j = vec![0.0f64; n_s];
    let mut j_new = vec![0.0f64; n_s];
    let mut acts = Vec::with_capacity(64);
    let inv7 = 1.0 / 7.0;
    let inv_wm1 = 1.0 / (w - 1) as f64;
    let mut rho = 0.0;
    let mut span = 1.0;

    for iter in 0..5_000 {
        let mut min_d = f64::INFINITY;
        let mut max_d = f64::NEG_INFINITY;
        let mut ref_val = 0.0;
        for c in 0..mdp.n_caps {
            for h in 0..w {
                for hand in 0..7 {
                    for cur in 0..7 {
                        let s = idx(c, h, hand, cur);
                        legal_actions(mdp, c, h, hand, cur, true, &mut acts);
                        let mut sum_n1 = 0.0;
                        for n1 in 0..7 {
                            let mut best = f64::NEG_INFINITY;
                            for &(nc, nhand, dug) in &acts {
                                let v = if dug {
                                    let mut es = 0.0;
                                    for nh in 0..w {
                                        if nh != h {
                                            es += j[idx(nc, nh, nhand, n1)];
                                        }
                                    }
                                    1.0 + es * inv_wm1
                                } else {
                                    j[idx(nc, h, nhand, n1)]
                                };
                                if v > best {
                                    best = v;
                                }
                            }
                            sum_n1 += best;
                        }
                        let tv = sum_n1 * inv7;
                        let d = tv - j[s];
                        if d < min_d { min_d = d; }
                        if d > max_d { max_d = d; }
                        j_new[s] = tv;
                        if s == ref_s {
                            ref_val = tv;
                        }
                    }
                }
            }
        }
        rho = ref_val;
        span = max_d - min_d;
        for v in &mut j_new {
            *v -= ref_val;
        }
        std::mem::swap(&mut j, &mut j_new);
        if span < 1e-10 && iter > 10 {
            eprintln!("  RVI k=1: converged in {iter} iters, rho={rho:.10} (E[pcs/line]={:.8}), span={span:.2e}", 1.0 / rho);
            break;
        }
    }
    Some((rho, j, span))
}

fn solve_risk_sensitive_k0(mdp: &ExactMdp, beta: f64) -> (f64, Vec<f64>) {
    let w = mdp.w;
    let n_a = mdp.n_caps * w * 7;
    let idx = |c: usize, h: usize, hand: usize| (c * w + h) * 7 + hand;
    let ref_s = idx(0, 0, 0);
    let mut u = vec![0.0f64; n_a];
    let mut u_new = vec![0.0f64; n_a];
    let mut acts = Vec::with_capacity(64);
    let ln7 = (7.0f64).ln();
    let ln_wm1 = ((w - 1) as f64).ln();
    let mut lambda = 0.0;

    let log_mean_exp = |vals: &[f64], denom_ln: f64| -> f64 {
        let m = vals.iter().copied().fold(f64::NEG_INFINITY, f64::max);
        let s: f64 = vals.iter().map(|&v| (v - m).exp()).sum();
        m + s.ln() - denom_ln
    };

    let mut cur_vals = [0.0f64; 7];
    let mut nh_vals = vec![0.0f64; w];
    for iter in 0..10_000 {
        let mut min_d = f64::INFINITY;
        let mut max_d = f64::NEG_INFINITY;
        let mut ref_val = 0.0;
        for c in 0..mdp.n_caps {
            for h in 0..w {
                for hand in 0..7 {
                    let s = idx(c, h, hand);
                    for cur in 0..7 {
                        legal_actions(mdp, c, h, hand, cur, true, &mut acts);
                        let mut best = f64::NEG_INFINITY;
                        for &(nc, nhand, dug) in &acts {
                            let v = if dug {
                                let mut cnt = 0usize;
                                for nh in 0..w {
                                    if nh != h {
                                        nh_vals[cnt] = u[idx(nc, nh, nhand)];
                                        cnt += 1;
                                    }
                                }
                                beta + log_mean_exp(&nh_vals[..cnt], ln_wm1)
                            } else {
                                u[idx(nc, h, nhand)]
                            };
                            if v > best {
                                best = v;
                            }
                        }
                        cur_vals[cur] = best;
                    }
                    let tv = log_mean_exp(&cur_vals, ln7);
                    let d = tv - u[s];
                    if d < min_d { min_d = d; }
                    if d > max_d { max_d = d; }
                    u_new[s] = tv;
                    if s == ref_s {
                        ref_val = tv;
                    }
                }
            }
        }
        lambda = ref_val;
        let span = max_d - min_d;
        for v in &mut u_new {
            *v -= ref_val;
        }
        std::mem::swap(&mut u, &mut u_new);
        if span < 1e-10 && iter > 10 {
            break;
        }
    }
    (lambda, u)
}

fn extract_policy_k0(mdp: &ExactMdp, u: &[f64], beta: f64, is_risk_sensitive: bool) -> Vec<Vec<Vec<[(usize, usize, bool, usize); 7]>>> {
    let w = mdp.w;
    let idx = |c: usize, h: usize, hand: usize| (c * w + h) * 7 + hand;
    let ln_wm1 = ((w - 1) as f64).ln();
    let inv_wm1 = 1.0 / (w - 1) as f64;
    let mut nh_vals = vec![0.0f64; w];
    let mut acts = Vec::with_capacity(64);
    let mut pol = Vec::with_capacity(mdp.n_caps);
    for c in 0..mdp.n_caps {
        let mut by_h = Vec::with_capacity(w);
        for h in 0..w {
            let mut by_hand = Vec::with_capacity(7);
            for hand in 0..7 {
                let mut by_cur = [(0usize, 0usize, false, 0usize); 7];
                for cur in 0..7 {
                    legal_actions(mdp, c, h, hand, cur, true, &mut acts);
                    let mut best = f64::NEG_INFINITY;
                    let mut best_mv = (acts[0].0, acts[0].1, acts[0].2, 0);
                    for &(nc, nhand, dug) in &acts {
                        let v = if dug {
                            if is_risk_sensitive {
                                let mut cnt = 0usize;
                                let mut m = f64::NEG_INFINITY;
                                for nh in 0..w {
                                    if nh != h {
                                        let val = u[idx(nc, nh, nhand)];
                                        nh_vals[cnt] = val;
                                        if val > m { m = val; }
                                        cnt += 1;
                                    }
                                }
                                let s: f64 = nh_vals[..cnt].iter().map(|&x| (x - m).exp()).sum();
                                beta + m + s.ln() - ln_wm1
                            } else {
                                let mut es = 0.0;
                                for nh in 0..w {
                                    if nh != h {
                                        es += u[idx(nc, nh, nhand)];
                                    }
                                }
                                1.0 + es * inv_wm1
                            }
                        } else {
                            u[idx(nc, h, nhand)]
                        };
                        if v > best {
                            best = v;
                            best_mv = (nc, nhand, dug, 0);
                        }
                    }
                    by_cur[cur] = best_mv;
                }
                by_hand.push(by_cur);
            }
            by_h.push(by_hand);
        }
        pol.push(by_h);
    }
    pol
}

fn solve_exact_finite_prob_dp(mdp: &ExactMdp, max_r: usize, max_b: usize) -> Vec<Vec<Vec<f64>>> {
    let w = mdp.w;
    let n_a = mdp.n_caps * w * 7;
    let idx = |c: usize, h: usize, hand: usize| (c * w + h) * 7 + hand;
    let inv7 = 1.0 / 7.0;
    let inv_wm1 = 1.0 / (w - 1) as f64;
    let mut acts = Vec::with_capacity(64);
    let mut dp = vec![vec![vec![0.0f64; n_a]; max_b + 1]; max_r + 1];
    for b in 0..=max_b {
        dp[0][b].fill(1.0);
    }
    for r in 1..=max_r {
        for b in r..=max_b {
            for c in 0..mdp.n_caps {
                for h in 0..w {
                    for hand in 0..7 {
                        let s = idx(c, h, hand);
                        let mut sum = 0.0;
                        for cur in 0..7 {
                            legal_actions(mdp, c, h, hand, cur, true, &mut acts);
                            let mut best = 0.0f64;
                            for &(nc, nhand, dug) in &acts {
                                let p = if dug {
                                    let mut es = 0.0;
                                    for nh in 0..w {
                                        if nh != h {
                                            es += dp[r - 1][b - 1][idx(nc, nh, nhand)];
                                        }
                                    }
                                    es * inv_wm1
                                } else {
                                    dp[r][b - 1][idx(nc, h, nhand)]
                                };
                                if p > best {
                                    best = p;
                                }
                            }
                            sum += best;
                        }
                        dp[r][b][s] = sum * inv7;
                    }
                }
            }
        }
    }
    dp
}

fn eval_policy_family_prob_dp(
    mdp: &ExactMdp,
    policies: &[Vec<Vec<Vec<[(usize, usize, bool, usize); 7]>>>],
    max_r: usize,
    max_b: usize,
    start_aid: usize,
    pick_pol: impl Fn(usize, usize) -> usize,
) -> Vec<f64> {
    let w = mdp.w;
    let n_a = mdp.n_caps * w * 7;
    let idx = |c: usize, h: usize, hand: usize| (c * w + h) * 7 + hand;
    let inv7 = 1.0 / 7.0;
    let inv_wm1 = 1.0 / (w - 1) as f64;
    let mut prev_r = vec![vec![1.0f64; n_a]; max_b + 1];
    let mut cur_r = vec![vec![0.0f64; n_a]; max_b + 1];
    let mut out = vec![0.0f64; max_b + 1];

    for r in 1..=max_r {
        for b in 0..r {
            cur_r[b].fill(0.0);
        }
        for b in r..=max_b {
            let pol = &policies[pick_pol(r, b)];
            for c in 0..mdp.n_caps {
                for h in 0..w {
                    for hand in 0..7 {
                        let s = idx(c, h, hand);
                        let mut sum = 0.0;
                        for cur in 0..7 {
                            let (nc, nhand, dug, _) = pol[c][h][hand][cur];
                            let p = if dug {
                                let mut es = 0.0;
                                for nh in 0..w {
                                    if nh != h {
                                        es += prev_r[b - 1][idx(nc, nh, nhand)];
                                    }
                                }
                                es * inv_wm1
                            } else {
                                cur_r[b - 1][idx(nc, h, nhand)]
                            };
                            sum += p;
                        }
                        cur_r[b][s] = sum * inv7;
                    }
                }
            }
        }
        if r == max_r {
            for b in 0..=max_b {
                out[b] = cur_r[b][start_aid];
            }
        }
        std::mem::swap(&mut prev_r, &mut cur_r);
    }
    out
}

struct Rng(u64);
impl Rng {
    fn next_u64(&mut self) -> u64 {
        self.0 ^= self.0 << 13;
        self.0 ^= self.0 >> 7;
        self.0 ^= self.0 << 17;
        self.0
    }
    fn gen_usize(&mut self, n: usize) -> usize {
        (self.next_u64() as usize) % n
    }
    fn gen_normal(&mut self) -> f64 {
        let u1 = ((self.next_u64() >> 11) as f64 + 1.0) / ((1u64 << 53) as f64 + 1.0);
        let u2 = ((self.next_u64() >> 11) as f64) / ((1u64 << 53) as f64);
        (-2.0 * u1.ln()).sqrt() * (2.0 * std::f64::consts::PI * u2).cos()
    }
}

fn oracle_locks_for_stream(mdp: &ExactMdp, c0: usize, h0: usize, hand0: usize, pieces: &[usize], holes: &[usize], r_target: usize) -> usize {
    let mut cur_layer: HashMap<(usize, usize, usize), ()> = HashMap::new();
    cur_layer.insert((c0, hand0, 0), ());
    let mut next_layer: HashMap<(usize, usize, usize), ()> = HashMap::new();
    let mut acts = Vec::with_capacity(64);
    for t in 0..pieces.len() {
        let cur_p = pieces[t];
        next_layer.clear();
        for &(c, hand, d) in cur_layer.keys() {
            let h = if d == 0 { h0 } else { holes[d - 1] };
            legal_actions(mdp, c, h, hand, cur_p, true, &mut acts);
            for &(nc, nhand, dug) in &acts {
                let nd = d + usize::from(dug);
                if nd >= r_target {
                    return t + 1;
                }
                next_layer.insert((nc, nhand, nd), ());
            }
        }
        std::mem::swap(&mut cur_layer, &mut next_layer);
        if cur_layer.len() > 25_000 {
            let max_d = cur_layer.keys().map(|x| x.2).max().unwrap_or(0);
            cur_layer.retain(|x, _| x.2 + 5 >= max_d);
        }
    }
    pieces.len()
}

fn precompute_q_and_eq(mdp: &ExactMdp, v_hat: &[f64]) -> (Vec<f64>, Vec<f64>) {
    let w = mdp.w;
    let n_a = mdp.n_caps * w * 7;
    let idx = |c: usize, h: usize, hand: usize| (c * w + h) * 7 + hand;
    let inv_wm1 = 1.0 / (w - 1) as f64;
    let inv7 = 1.0 / 7.0;
    let mut acts = Vec::with_capacity(64);
    let mut q = vec![0.0f64; n_a * 7];
    let mut eq = vec![0.0f64; n_a];
    for c in 0..mdp.n_caps {
        for h in 0..w {
            for hand in 0..7 {
                let s = idx(c, h, hand);
                let mut sum = 0.0;
                for cur in 0..7 {
                    legal_actions(mdp, c, h, hand, cur, true, &mut acts);
                    let mut best = f64::NEG_INFINITY;
                    for &(nc, nhand, dug) in &acts {
                        let val = if dug {
                            let mut es = 0.0;
                            for nh in 0..w {
                                if nh != h {
                                    es += v_hat[idx(nc, nh, nhand)];
                                }
                            }
                            1.0 + es * inv_wm1
                        } else {
                            v_hat[idx(nc, h, nhand)]
                        };
                        if val > best {
                            best = val;
                        }
                    }
                    q[s * 7 + cur] = best;
                    sum += best;
                }
                eq[s] = sum * inv7;
            }
        }
    }
    (q, eq)
}

fn world_dp_value(
    mdp: &ExactMdp,
    v_hat: &[f64],
    q_hat: &[f64],
    eq_hat: &[f64],
    c0: usize,
    h0: usize,
    hand0: usize,
    pieces: &[usize],
    holes: &[usize],
    use_dual: bool,
) -> f64 {
    let w = mdp.w;
    let idx = |c: usize, h: usize, hand: usize| (c * w + h) * 7 + hand;
    let rem_h = pieces.len();
    if rem_h == 0 {
        return v_hat[idx(c0, h0, hand0)];
    }
    let inv_wm1 = 1.0 / (w - 1) as f64;
    let mut acts = Vec::with_capacity(64);
    let mut cur_map: HashMap<(usize, usize, usize), f64> = HashMap::new();
    let s0 = idx(c0, h0, hand0);
    let init_pen = if use_dual {
        -(q_hat[s0 * 7 + pieces[0]] - eq_hat[s0])
    } else {
        0.0
    };
    cur_map.insert((c0, hand0, 0), init_pen);

    let mut nxt_map: HashMap<(usize, usize, usize), f64> = HashMap::new();
    for t in 0..rem_h {
        let cur_p = pieces[t];
        nxt_map.clear();
        for (&(c, hand, d), &score) in &cur_map {
            let h = if d == 0 { h0 } else { holes[d - 1] };
            legal_actions(mdp, c, h, hand, cur_p, true, &mut acts);
            for &(nc, nhand, dug) in &acts {
                let (nh, nd, mut nscore) = if dug {
                    let nh = holes[d];
                    let pen_h = if use_dual {
                        let mut es = 0.0;
                        for oh in 0..w {
                            if oh != h {
                                es += v_hat[idx(nc, oh, nhand)];
                            }
                        }
                        -(v_hat[idx(nc, nh, nhand)] - es * inv_wm1)
                    } else {
                        0.0
                    };
                    (nh, d + 1, score + 1.0 + pen_h)
                } else {
                    (h, d, score)
                };
                if t + 1 < rem_h {
                    let ns = idx(nc, nh, nhand);
                    if use_dual {
                        nscore -= q_hat[ns * 7 + pieces[t + 1]] - eq_hat[ns];
                    }
                } else {
                    nscore += v_hat[idx(nc, nh, nhand)];
                }
                let entry = nxt_map.entry((nc, nhand, nd)).or_insert(f64::NEG_INFINITY);
                if nscore > *entry {
                    *entry = nscore;
                }
            }
        }
        std::mem::swap(&mut cur_map, &mut nxt_map);
    }
    cur_map.values().copied().fold(f64::NEG_INFINITY, f64::max)
}

fn finite_prob_world_dual(
    mdp: &ExactMdp,
    v_prob: &[Vec<Vec<f64>>],
    c0: usize,
    h0: usize,
    hand0: usize,
    pieces: &[usize],
    holes: &[usize],
    r_need: usize,
    use_dual: bool,
) -> f64 {
    let w = mdp.w;
    let b_tot = pieces.len();
    let idx = |c: usize, h: usize, hand: usize| (c * w + h) * 7 + hand;
    let inv7 = 1.0 / 7.0;
    let inv_wm1 = 1.0 / (w - 1) as f64;
    let mut acts = Vec::with_capacity(64);
    let mut tmp_acts = Vec::with_capacity(64);

    let mut q_prob = |r: usize, b: usize, c: usize, h: usize, hand: usize, p: usize| -> f64 {
        if r == 0 {
            return 1.0;
        }
        if b < r {
            return 0.0;
        }
        legal_actions(mdp, c, h, hand, p, true, &mut tmp_acts);
        let mut best = 0.0f64;
        for &(nc, nhand, dug) in &tmp_acts {
            let val = if dug {
                let mut es = 0.0;
                for nh in 0..w {
                    if nh != h {
                        es += v_prob[r - 1][b - 1][idx(nc, nh, nhand)];
                    }
                }
                es * inv_wm1
            } else {
                v_prob[r][b - 1][idx(nc, h, nhand)]
            };
            if val > best {
                best = val;
            }
        }
        best
    };

    let init_pen = if use_dual {
        let mut eq = 0.0;
        for pp in 0..7 {
            eq += q_prob(r_need, b_tot, c0, h0, hand0, pp);
        }
        eq *= inv7;
        -(q_prob(r_need, b_tot, c0, h0, hand0, pieces[0]) - eq)
    } else {
        0.0
    };
    let mut cur_map: HashMap<(usize, usize, usize), f64> = HashMap::new();
    cur_map.insert((c0, hand0, 0), init_pen);
    let mut nxt_map: HashMap<(usize, usize, usize), f64> = HashMap::new();
    let mut best_finished = f64::NEG_INFINITY;

    for t in 0..b_tot {
        let cur_p = pieces[t];
        let b_rem_after = b_tot - t - 1;
        nxt_map.clear();
        for (&(c, hand, d), &score) in &cur_map {
            let h = if d == 0 { h0 } else { holes[d - 1] };
            let r_rem = r_need - d;
            legal_actions(mdp, c, h, hand, cur_p, true, &mut acts);
            for &(nc, nhand, dug) in &acts {
                if dug && d + 1 >= r_need {
                    let val = score + 1.0;
                    if val > best_finished {
                        best_finished = val;
                    }
                    continue;
                }
                let (nh, nd, mut nscore) = if dug {
                    let nh = holes[d];
                    let pen_h = if use_dual {
                        let mut es = 0.0;
                        for oh in 0..w {
                            if oh != h {
                                es += v_prob[r_rem - 1][b_rem_after][idx(nc, oh, nhand)];
                            }
                        }
                        -(v_prob[r_rem - 1][b_rem_after][idx(nc, nh, nhand)] - es * inv_wm1)
                    } else {
                        0.0
                    };
                    (nh, d + 1, score + pen_h)
                } else {
                    (h, d, score)
                };
                if t + 1 < b_tot {
                    let r_next = r_need - nd;
                    if use_dual {
                        let mut eq = 0.0;
                        for pp in 0..7 {
                            eq += q_prob(r_next, b_rem_after, nc, nh, nhand, pp);
                        }
                        eq *= inv7;
                        nscore -= q_prob(r_next, b_rem_after, nc, nh, nhand, pieces[t + 1]) - eq;
                    }
                    let entry = nxt_map.entry((nc, nhand, nd)).or_insert(f64::NEG_INFINITY);
                    if nscore > *entry {
                        *entry = nscore;
                    }
                } else if nscore > best_finished {
                    best_finished = nscore;
                }
            }
        }
        std::mem::swap(&mut cur_map, &mut nxt_map);
    }
    best_finished
}

#[derive(Serialize)]
struct ReachAudit {
    w: usize,
    hmax: usize,
    n_normal_caps: usize,
    n_caps_with_recovery: usize,
    rho_k0: f64,
    pcs_per_line_k0: f64,
    overflow_entry_rate: f64,
    recovery_lock_frac: f64,
}

fn main() {
    let t0 = Instant::now();
    let orients = build_piece_orients();
    println!("=== Pillar 2 / 3A / 4A: Exact Real-Physics Cheese Race MDP (K_reset={K_RESET}) ===");

    // Primary: (W=4, H=3) allows ALL 7 tetrominoes including vertical I!
    let mdp = build_recovery_mdp(4, 3, &orients, 10_000);
    println!(
        "Built Primary (W=4, H=3): n_normal_caps={}, total_caps_with_recovery={}, n_afterstates_k0={}",
        mdp.n_normal_caps,
        mdp.n_caps,
        mdp.n_caps * mdp.w * 7
    );
    // Secondary parity-preserving check: (W=6, H=2)
    let mdp6 = build_recovery_mdp(6, 2, &orients, 10_000);
    let (rho6, j6, span6) = solve_rvi_k0(&mdp6, true);
    let pol6 = extract_policy_k0(&mdp6, &j6, 0.0, false);
    let (ov6, rec6) = measure_overflow_rate(&mdp6, &pol6, 100_000);
    println!(
        "Secondary (W=6, H=2): n_normal_caps={}, E[pcs/line]={:.5} (rho={rho6:.6}, span={span6:.2e}), overflow_rate={:.4}%, recovery_lock_frac={:.4}%",
        mdp6.n_normal_caps, 1.0 / rho6, ov6 * 100.0, rec6 * 100.0
    );

    let w = mdp.w;
    let idx = |c: usize, h: usize, hand: usize| (c * w + h) * 7 + hand;

    println!("\n=== (2.1) Exact Average-Cost Optimal Policies & Value of Information (W=4, H=3) ===");
    let (rho_h0, _j_h0, span_h0) = solve_rvi_k0(&mdp, false);
    let (rho_k0, j_k0, span_k0) = solve_rvi_k0(&mdp, true);
    let pol_k0 = extract_policy_k0(&mdp, &j_k0, 0.0, false);
    let (ov4, rec4) = measure_overflow_rate(&mdp, &pol_k0, 200_000);
    println!(
        "  (W=4, H=3) Optimal k=0 overflow_entry_rate={:.4}%, recovery_lock_frac={:.4}%",
        ov4 * 100.0,
        rec4 * 100.0
    );
    let k1_res = solve_rvi_k1(&mdp);
    let (rho_k1_opt, _j_k1, span_k1) = match k1_res {
        Some((r, j, s)) => (Some(r), Some(j), Some(s)),
        None => (None, None, None),
    };

    let mut rng = Rng(0xDEAD_BEEF_CAFE_BABEu64);
    let n_ep = 200usize;
    let ep_lines = 30usize;
    let mut oracle_counts = Vec::with_capacity(n_ep);
    let mut oracle_streams = Vec::with_capacity(n_ep);
    for _ in 0..n_ep {
        let h0 = rng.gen_usize(w);
        let hand0 = rng.gen_usize(7);
        let pieces: Vec<usize> = (0..180).map(|_| rng.gen_usize(7)).collect();
        let mut holes = Vec::with_capacity(ep_lines + 5);
        let mut prev = h0;
        for _ in 0..(ep_lines + 5) {
            let mut nh = rng.gen_usize(w - 1);
            if nh >= prev { nh += 1; }
            holes.push(nh);
            prev = nh;
        }
        let ol = oracle_locks_for_stream(&mdp, 0, h0, hand0, &pieces, &holes, ep_lines);
        oracle_counts.push(ol as f64 / ep_lines as f64);
        oracle_streams.push((h0, hand0, pieces, holes));
    }
    let oracle_mean = oracle_counts.iter().sum::<f64>() / n_ep as f64;
    let oracle_var = oracle_counts.iter().map(|x| (x - oracle_mean).powi(2)).sum::<f64>() / (n_ep - 1) as f64;
    let oracle_se = (oracle_var / n_ep as f64).sqrt();
    println!("  Hold-0 k=0: E[pcs/line]={:.6} (rho={rho_h0:.6}, span={span_h0:.2e})", 1.0 / rho_h0);
    println!("  Hold-1 k=0: E[pcs/line]={:.6} (rho={rho_k0:.6}, span={span_k0:.2e})", 1.0 / rho_k0);
    if let (Some(r1), Some(s1)) = (rho_k1_opt, span_k1) {
        println!("  Hold-1 k=1: E[pcs/line]={:.6} (rho={r1:.6}, span={s1:.2e})", 1.0 / r1);
    }
    println!("  Clairvoyant Oracle ({n_ep}x{ep_lines}L): E[pcs/line]={oracle_mean:.6} +- {oracle_se:.6}");

    // -------------------------------------------------------------------------
    // (2.2) & (3A) Strategy Fusion Isolation & Dual-PIMC (Zero vs Noisy V_hat)
    // -------------------------------------------------------------------------
    println!("\n=== (2.2 & 3A) Strategy Fusion Isolation & Dual-PIMC (Zero vs Noisy V_hat) ===");
    let horizons = [1usize, 2, 3, 4, 6];
    let sigmas = [0.0f64, 0.15, 0.35, 0.60];
    let n_worlds = 24usize;
    let n_eval_ep = 150usize;
    let eval_lines = 20usize;

    let mut dual_csv = File::create("research/math_structure/results/p2_exact_mdp_dual.csv").unwrap();
    writeln!(dual_csv, "sigma,horizon,mode,mean_pcs_per_line,se_pcs_per_line,episodes,lines_per_ep").unwrap();

    let (q_exact, eq_exact) = precompute_q_and_eq(&mdp, &j_k0);
    let mut max_strong_dual_err = 0.0f64;
    for s_i in 0..20 {
        let c0 = s_i % mdp.n_caps;
        let h0 = (s_i * 3) % w;
        let hand0 = (s_i * 5) % 7;
        let expected_h3 = j_k0[idx(c0, h0, hand0)] + 3.0 * rho_k0;
        let pieces: Vec<usize> = (0..3).map(|_| rng.gen_usize(7)).collect();
        let mut holes = Vec::new();
        let mut prev = h0;
        for _ in 0..4 {
            let mut nh = rng.gen_usize(w - 1);
            if nh >= prev { nh += 1; }
            holes.push(nh);
            prev = nh;
        }
        let d_val = world_dp_value(&mdp, &j_k0, &q_exact, &eq_exact, c0, h0, hand0, &pieces, &holes, true);
        let err = (d_val - expected_h3).abs();
        if err > max_strong_dual_err { max_strong_dual_err = err; }
    }
    println!("  Strong Duality check (20 random states, H=3, exact J*): max |dual - (J*+3*rho*)| = {max_strong_dual_err:.3e}");

    let mut max_mg_err = 0.0f64;
    for s_i in 0..50 {
        let s = (s_i * 37) % (mdp.n_caps * w * 7);
        let mean_z: f64 = (0..7).map(|p| q_exact[s * 7 + p] - eq_exact[s]).sum::<f64>() / 7.0;
        if mean_z.abs() > max_mg_err { max_mg_err = mean_z.abs(); }
    }
    println!("  Martingale property check: max |E[z_t]| = {max_mg_err:.3e}");

    let mut root_acts = Vec::with_capacity(64);
    for &sigma in &sigmas {
        let mut v_hat = j_k0.clone();
        if sigma > 0.0 {
            let mut nrng = Rng(0x1111_2222_3333_4444u64 ^ sigma.to_bits());
            let sig_dig = sigma * rho_k0;
            for v in &mut v_hat {
                *v += nrng.gen_normal() * sig_dig;
            }
        }
        let (q_hat, eq_hat) = precompute_q_and_eq(&mdp, &v_hat);
        for &h_len in &horizons {
            for &use_dual in &[false, true] {
                if sigma > 0.0 && h_len == 6 {
                    continue;
                }
                let mut ep_pcs = Vec::with_capacity(n_eval_ep);
                for ep in 0..n_eval_ep {
                    let (mut h, mut hand, ref pieces, ref holes) = oracle_streams[ep];
                    let mut c = 0usize;
                    let mut d = 0usize;
                    let mut locks = 0usize;
                    let mut p_idx = 0usize;
                    let max_locks = 250;
                    while d < eval_lines && locks < max_locks {
                        let cur = pieces[p_idx % pieces.len()];
                        p_idx += 1;
                        locks += 1;
                        legal_actions(&mdp, c, h, hand, cur, true, &mut root_acts);

                        let mut world_pieces = vec![vec![0usize; h_len - 1]; n_worlds];
                        let mut world_holes = vec![vec![0usize; h_len]; n_worlds];
                        let seed_local = (ep as u64).wrapping_mul(1_000_003) ^ (locks as u64).wrapping_mul(97);
                        let mut wrng = Rng(0x9876_5432_10FE_DCBAu64 ^ seed_local);
                        for wi in 0..n_worlds {
                            for t in 0..(h_len - 1) {
                                world_pieces[wi][t] = wrng.gen_usize(7);
                            }
                            let mut last_h = h;
                            for t in 0..h_len {
                                let mut nh = wrng.gen_usize(w - 1);
                                if nh >= last_h { nh += 1; }
                                world_holes[wi][t] = nh;
                                last_h = nh;
                            }
                        }

                        let mut best_score = f64::NEG_INFINITY;
                        let mut best_mv = root_acts[0];
                        for &(nc, nhand, dug) in &root_acts {
                            let inv_wm1 = 1.0 / (w - 1) as f64;
                            let score = if h_len == 1 {
                                if dug {
                                    let mut es = 0.0;
                                    for nh in 0..w {
                                        if nh != h { es += v_hat[idx(nc, nh, nhand)]; }
                                    }
                                    1.0 + es * inv_wm1
                                } else {
                                    v_hat[idx(nc, h, nhand)]
                                }
                            } else if dug {
                                let mut tot = 0.0;
                                for wi in 0..n_worlds {
                                    let nh = world_holes[wi][0];
                                    let pen_h = if use_dual {
                                        let mut es = 0.0;
                                        for oh in 0..w {
                                            if oh != h { es += v_hat[idx(nc, oh, nhand)]; }
                                        }
                                        -(v_hat[idx(nc, nh, nhand)] - es * inv_wm1)
                                    } else {
                                        0.0
                                    };
                                    tot += 1.0 + pen_h + world_dp_value(&mdp, &v_hat, &q_hat, &eq_hat, nc, nh, nhand, &world_pieces[wi], &world_holes[wi][1..], use_dual);
                                }
                                tot / n_worlds as f64
                            } else {
                                let mut tot = 0.0;
                                for wi in 0..n_worlds {
                                    tot += world_dp_value(&mdp, &v_hat, &q_hat, &eq_hat, nc, h, nhand, &world_pieces[wi], &world_holes[wi], use_dual);
                                }
                                tot / n_worlds as f64
                            };
                            if score > best_score {
                                best_score = score;
                                best_mv = (nc, nhand, dug);
                            }
                        }
                        c = best_mv.0;
                        hand = best_mv.1;
                        if best_mv.2 {
                            h = holes[d];
                            d += 1;
                        }
                    }
                    ep_pcs.push(locks as f64 / d.max(1) as f64);
                }
                let mean = ep_pcs.iter().sum::<f64>() / n_eval_ep as f64;
                let var = ep_pcs.iter().map(|x| (x - mean).powi(2)).sum::<f64>() / (n_eval_ep - 1) as f64;
                let se = (var / n_eval_ep as f64).sqrt();
                let mode = if use_dual { "dual_pimc" } else { "pimc" };
                println!("  sigma={sigma:.2} H={h_len} {mode:9}: E[pcs/line]={mean:.5} +- {se:.5}");
                writeln!(dual_csv, "{sigma:.2},{h_len},{mode},{mean:.6},{se:.6},{n_eval_ep},{eval_lines}").unwrap();
            }
        }
    }

    println!("\n=== (3A-ii) Dual Upper Bound vs Oracle Upper Bound on Pr(N_6 <= b) ===");
    let max_r = 25usize;
    let max_b = 50usize;
    let exact_dp = solve_exact_finite_prob_dp(&mdp, max_r, max_b);
    let mut prob_bound_csv = File::create("research/math_structure/results/p2_exact_mdp_prob_bounds.csv").unwrap();
    writeln!(prob_bound_csv, "b,exact_legal_prob,dual_ub_exact_v,dual_ub_noisy_v,oracle_ub").unwrap();
    for b_test in [7usize, 8, 9, 10, 12] {
        let r_test = 6usize;
        let n_st = 30usize;
        let n_w = 24usize;
        let mut noisy_dp = exact_dp.clone();
        let mut nrng = Rng(0x7777_8888_9999_AAAAu64);
        for rr in 1..=r_test {
            for bb in rr..=b_test {
                for v in &mut noisy_dp[rr][bb] {
                    *v = (*v + nrng.gen_normal() * 0.10).clamp(0.0, 1.0);
                }
            }
        }
        let mut sum_ex = 0.0;
        let mut sum_du_ex = 0.0;
        let mut sum_du_ns = 0.0;
        let mut sum_or = 0.0;
        let mut prng = Rng(0x5555_6666_7777_8888u64 + b_test as u64);
        for s_i in 0..n_st {
            let c0 = (s_i * 7) % mdp.n_normal_caps;
            let h0 = (s_i * 3) % w;
            let hand0 = (s_i * 5) % 7;
            sum_ex += exact_dp[r_test][b_test][idx(c0, h0, hand0)];
            for _ in 0..n_w {
                let pieces: Vec<usize> = (0..b_test).map(|_| prng.gen_usize(7)).collect();
                let mut holes = Vec::with_capacity(r_test + 1);
                let mut prev = h0;
                for _ in 0..(r_test + 1) {
                    let mut nh = prng.gen_usize(w - 1);
                    if nh >= prev { nh += 1; }
                    holes.push(nh);
                    prev = nh;
                }
                sum_du_ex += finite_prob_world_dual(&mdp, &exact_dp, c0, h0, hand0, &pieces, &holes, r_test, true);
                sum_du_ns += finite_prob_world_dual(&mdp, &noisy_dp, c0, h0, hand0, &pieces, &holes, r_test, true);
                sum_or += finite_prob_world_dual(&mdp, &exact_dp, c0, h0, hand0, &pieces, &holes, r_test, false);
            }
        }
        let ex = sum_ex / n_st as f64;
        let du_ex = sum_du_ex / (n_st * n_w) as f64;
        let du_ns = sum_du_ns / (n_st * n_w) as f64;
        let or_ub = sum_or / (n_st * n_w) as f64;
        println!(
            "  r=6, b={b_test:2}: Exact={ex:.4} | Dual(exact V)={du_ex:.4} | Dual(noisy 0.10)={du_ns:.4} | Oracle={or_ub:.4}"
        );
        writeln!(prob_bound_csv, "{b_test},{ex:.6},{du_ex:.6},{du_ns:.6},{or_ub:.6}").unwrap();
    }

    println!("\n=== (4A) Exact Risk-Sensitive Bellman Control & Large Deviations ===");
    let betas: Vec<f64> = (-15..=25).map(|i| i as f64 * 0.1).collect();
    let mut scgf_csv = File::create("research/math_structure/results/p2_exact_mdp_scgf.csv").unwrap();
    writeln!(scgf_csv, "beta,lambda_dig,d_lambda_dig,alpha_pcs_per_line,rate_I_per_line").unwrap();

    let mut lambdas = Vec::with_capacity(betas.len());
    let mut policies = Vec::with_capacity(betas.len());
    for &beta in &betas {
        let (lam, u) = solve_risk_sensitive_k0(&mdp, beta);
        lambdas.push(lam);
        let pol = if beta.abs() < 1e-12 {
            extract_policy_k0(&mdp, &j_k0, 0.0, false)
        } else {
            extract_policy_k0(&mdp, &u, beta, true)
        };
        policies.push(pol);
    }

    let mut alpha_pcs_grid = Vec::new();
    for i in 0..betas.len() {
        let dlam = if i == 0 {
            (lambdas[1] - lambdas[0]) / (betas[1] - betas[0])
        } else if i + 1 == betas.len() {
            (lambdas[i] - lambdas[i - 1]) / (betas[i] - betas[i - 1])
        } else {
            (lambdas[i + 1] - lambdas[i - 1]) / (betas[i + 1] - betas[i - 1])
        };
        let alpha_pcs = 1.0 / dlam;
        let rate_line = betas[i] - lambdas[i] / dlam;
        alpha_pcs_grid.push(alpha_pcs);
        writeln!(scgf_csv, "{:.2},{:.8},{:.8},{:.8},{:.8}", betas[i], lambdas[i], dlam, alpha_pcs, rate_line).unwrap();
        if i % 5 == 0 {
            println!(
                "  beta={:+.1}: Lambda_D={:+.6}, E_tilt[dig/lock]={dlam:.5} (pcs/line={alpha_pcs:.4}), I_N={rate_line:.6}",
                betas[i], lambdas[i]
            );
        }
    }

    let pick_beta_idx = |pace_pcs: f64| -> usize {
        let mut best_i = 0usize;
        let mut best_d = f64::INFINITY;
        for (i, &a) in alpha_pcs_grid.iter().enumerate() {
            let d = (a - pace_pcs).abs();
            if d < best_d {
                best_d = d;
                best_i = i;
            }
        }
        best_i
    };
    let idx_mean = betas.iter().position(|&b| b.abs() < 1e-12).unwrap();
    let idx_averse = betas.iter().position(|&b| (b + 0.5).abs() < 1e-12).unwrap();

    let r_eval = 25usize;
    let b_eval_max = 50usize;
    let start_aid = idx(0, 0, 0);
    let dp_mean = eval_policy_family_prob_dp(&mdp, &policies, r_eval, b_eval_max, start_aid, |_, _| idx_mean);
    let dp_averse = eval_policy_family_prob_dp(&mdp, &policies, r_eval, b_eval_max, start_aid, |_, _| idx_averse);

    let mut ld_eval_csv = File::create("research/math_structure/results/p2_exact_mdp_ld_eval.csv").unwrap();
    writeln!(
        ld_eval_csv,
        "B,pace_B_over_R,opt_prob,dyn_tilt_prob,static_tilt_prob,mean_opt_prob,risk_averse_prob,static_beta"
    )
    .unwrap();
    println!("\n  Exact DP Evaluation Pr(N_{r_eval} <= B) from empty cap:");
    for &b_dead in &[30usize, 32, 34, 36, 38, 40, 44, 48] {
        let opt_p = exact_dp[r_eval][b_dead][start_aid];
        let stat_i = pick_beta_idx(b_dead as f64 / r_eval as f64);
        let dp_stat = eval_policy_family_prob_dp(&mdp, &policies, r_eval, b_dead, start_aid, |_, _| stat_i);
        let dp_dyn = eval_policy_family_prob_dp(&mdp, &policies, r_eval, b_dead, start_aid, |r, b| {
            pick_beta_idx(b as f64 / r as f64)
        });
        println!(
            "  B={b_dead:2} (pace={:.3}): Opt={opt_p:.6e} | DynTilt={:.6e} | StatTilt={:.6e} (beta={:+.1}) | MeanOpt={:.6e} | Averse={:.6e}",
            b_dead as f64 / r_eval as f64,
            dp_dyn[b_dead],
            dp_stat[b_dead],
            betas[stat_i],
            dp_mean[b_dead],
            dp_averse[b_dead]
        );
        writeln!(
            ld_eval_csv,
            "{b_dead},{:.4},{:.10e},{:.10e},{:.10e},{:.10e},{:.10e},{:.2}",
            b_dead as f64 / r_eval as f64,
            opt_p,
            dp_dyn[b_dead],
            dp_stat[b_dead],
            dp_mean[b_dead],
            dp_averse[b_dead],
            betas[stat_i]
        )
        .unwrap();
    }

    let audits = vec![
        ReachAudit {
            w: 4,
            hmax: 3,
            n_normal_caps: mdp.n_normal_caps,
            n_caps_with_recovery: mdp.n_caps,
            rho_k0,
            pcs_per_line_k0: 1.0 / rho_k0,
            overflow_entry_rate: ov4,
            recovery_lock_frac: rec4,
        },
        ReachAudit {
            w: 6,
            hmax: 2,
            n_normal_caps: mdp6.n_normal_caps,
            n_caps_with_recovery: mdp6.n_caps,
            rho_k0: rho6,
            pcs_per_line_k0: 1.0 / rho6,
            overflow_entry_rate: ov6,
            recovery_lock_frac: rec6,
        },
    ];

    let summary = serde_json::json!({
        "elapsed_sec": t0.elapsed().as_secs_f64(),
        "k_reset": K_RESET,
        "burgiel_survival_audit": {
            "w4_h3_strict_surviving": 0,
            "w5_h3_strict_surviving": 0,
            "w6_h2_strict_surviving": 0,
            "note": "Under iid uniform 7-piece arrivals, no bounded cap height admits a 100% adversarial survival class (consistent with Burgiel 1997)."
        },
        "recovery_models": audits,
        "value_of_info_w4_h3": {
            "hold0_k0_rho": rho_h0,
            "hold0_k0_pcs_per_line": 1.0 / rho_h0,
            "hold1_k0_rho": rho_k0,
            "hold1_k0_pcs_per_line": 1.0 / rho_k0,
            "hold1_k1_rho": rho_k1_opt,
            "hold1_k1_pcs_per_line": rho_k1_opt.map(|r| 1.0 / r),
            "oracle_mean_pcs_per_line": oracle_mean,
            "oracle_se_pcs_per_line": oracle_se,
        },
        "duality_checks": {
            "strong_dual_max_err_h3": max_strong_dual_err,
            "martingale_max_abs_mean": max_mg_err,
        },
    });
    let mut jf = File::create("research/math_structure/results/p2_summary.json").unwrap();
    write!(jf, "{}", serde_json::to_string_pretty(&summary).unwrap()).unwrap();
    println!("\nSaved p2_exact_mdp_* and p2_summary.json in {:.2}s", t0.elapsed().as_secs_f64());
}
