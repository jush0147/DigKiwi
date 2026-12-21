//! Neon Next-Stage Study: Risk-Sensitive Multiplicative Martingale Duality
//! & Risk-Fusion Amplification on Exact Real-Physics (W=4, H=3) Cheese Race MDP.
//!
//! Fixes the beta < 0 operator sign from math-structure-study (#22) by using:
//! - max_a on E[exp(beta * d + u(s'))] for beta > 0 (risk-seeking: maximize E[exp(beta D_B)])
//! - min_a on E[exp(beta * d + u(s'))] for beta < 0 (risk-averse: minimize E[exp(beta D_B)],
//!   equivalently maximize certainty equivalent (1/beta) log E[exp(beta D_B)]!)
//!
//! Verifies:
//! 1. Complete two-sided controlled SCGF Lambda_D(beta) for beta in [-1.5, +2.0] with zero stalling collapse.
//! 2. Exact fast-tail Pr(D_B >= 25) AND slow-tail failure Pr(D_B < 25) via exact DP policy evaluation.
//! 3. Exact Risk-Sensitive Multiplicative Martingale Duality Z_H^RS (strong duality + zero-mean).
//! 4. Exact Risk-Fusion amplification comparing unpenalized Tilted-PIMC vs Tilted-Dual-PIMC
//!    across beta in {-0.5, 0.0, +0.8, +1.5}, sigma in {0.0, 0.15, 0.35}, H in {1, 2, 3, 4},
//!    plus exact DP tail evaluation of H=2 stationary tilted-PIMC vs tilted-dual-PIMC policies.

use std::collections::{HashMap, VecDeque};
use std::fs::File;
use std::io::Write;
use std::time::Instant;

const K_RESET: usize = 6;
const W_DEF: usize = 4;
const H_DEF: usize = 3;

#[derive(Clone, Copy)]
struct Rng(u64);
impl Rng {
    #[inline]
    fn next_u64(&mut self) -> u64 {
        let mut x = self.0;
        x ^= x << 13;
        x ^= x >> 7;
        x ^= x << 17;
        self.0 = x;
        x
    }
    #[inline]
    fn gen_usize(&mut self, n: usize) -> usize {
        (self.next_u64() as usize) % n
    }
    #[inline]
    fn gen_f64(&mut self) -> f64 {
        ((self.next_u64() >> 11) as f64) * (1.0 / ((1u64 << 53) as f64))
    }
    #[inline]
    fn gen_normal(&mut self) -> f64 {
        let u1 = (self.gen_f64()).max(1e-12);
        let u2 = self.gen_f64();
        (-2.0 * u1.ln()).sqrt() * (2.0 * std::f64::consts::PI * u2).cos()
    }
}

#[derive(Clone, Debug)]
struct Orient {
    h: usize,
    w: usize,
    rows: Vec<u16>,
}

fn build_piece_orients() -> [Vec<Orient>; 7] {
    let base: [Vec<(i32, i32)>; 7] = [
        vec![(0, 0), (0, 1), (0, 2), (0, 3)],
        vec![(0, 0), (0, 1), (1, 0), (1, 1)],
        vec![(0, 0), (0, 1), (0, 2), (1, 1)],
        vec![(0, 0), (0, 1), (1, 1), (1, 2)],
        vec![(0, 1), (0, 2), (1, 0), (1, 1)],
        vec![(0, 0), (0, 1), (0, 2), (1, 0)],
        vec![(0, 0), (0, 1), (0, 2), (1, 2)],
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
            cur = cur.into_iter().map(|(y, x)| (-x, y)).collect();
        }
        out
    })
}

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
            if uy < hmax && (rows[uy] & mask != 0) {
                return None;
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
    let mut new_cap = 0u32;
    for r in 0..klen {
        new_cap |= kept[r] << (r * w);
    }
    Some((new_cap, dug))
}

#[derive(Clone)]
struct ExactMdp {
    w: usize,
    n_normal_caps: usize,
    n_caps: usize,
    trans: Vec<Vec<Vec<Vec<(usize, bool)>>>>,
    recovery_entry: usize,
}

impl ExactMdp {
    #[inline]
    fn idx(&self, c: usize, h: usize, hand: usize) -> usize {
        (c * self.w + h) * 7 + hand
    }
    #[inline]
    fn n_states(&self) -> usize {
        self.n_caps * self.w * 7
    }
}

fn build_recovery_mdp(w: usize, hmax: usize, orients: &[Vec<Orient>; 7]) -> ExactMdp {
    let full = (1u32 << w) - 1;
    let mut cap_to_id: HashMap<u32, usize> = HashMap::new();
    let mut caps = Vec::new();
    let mut queue = VecDeque::new();
    cap_to_id.insert(0, 0);
    caps.push(0u32);
    queue.push_back(0u32);
    let mut trans_raw = Vec::new();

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
    let n_reset_states = K_RESET - 1;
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
    for rem_idx in 0..n_reset_states {
        let next_cap = if rem_idx == 0 { 0 } else { n_normal + rem_idx - 1 };
        trans.push(vec![vec![vec![(next_cap, false)]; 7]; w]);
    }
    ExactMdp { w, n_normal_caps: n_normal, n_caps, trans, recovery_entry }
}

#[inline]
fn legal_actions(mdp: &ExactMdp, c: usize, h: usize, hand: usize, cur: usize, out: &mut Vec<(usize, usize, bool)>) {
    out.clear();
    if c >= mdp.n_normal_caps {
        let nc = mdp.trans[c][h][0][0].0;
        out.push((nc, hand, false));
        return;
    }
    let opts = [(cur, hand), (hand, cur)];
    let n_opts = if cur != hand { 2 } else { 1 };
    for &(use_p, nhand) in &opts[..n_opts] {
        for &(nc, dug) in &mdp.trans[c][h][use_p] {
            out.push((nc, nhand, dug));
        }
    }
    if out.is_empty() {
        out.push((mdp.recovery_entry, hand, false));
    }
}

#[inline]
fn log_mean_exp(xs: &[f64], denom_ln: f64) -> f64 {
    let mut m = f64::NEG_INFINITY;
    for &x in xs {
        if x > m { m = x; }
    }
    let s: f64 = xs.iter().map(|&x| (x - m).exp()).sum();
    m + s.ln() - denom_ln
}

/// Average-reward RVI (maximizing digs/piece rho).
fn solve_avg_dig_k0(mdp: &ExactMdp) -> (f64, Vec<f64>) {
    let n = mdp.n_states();
    let w = mdp.w;
    let mut j = vec![0.0f64; n];
    let mut j_new = vec![0.0f64; n];
    let mut acts = Vec::with_capacity(64);
    let ref_s = mdp.idx(0, 0, 0);
    let inv_wm1 = 1.0 / (w - 1) as f64;
    let mut rho = 0.0;

    for iter in 0..10_000 {
        let mut min_d = f64::INFINITY;
        let mut max_d = f64::NEG_INFINITY;
        let mut ref_val = 0.0;
        for c in 0..mdp.n_caps {
            for h in 0..w {
                for hand in 0..7 {
                    let s = mdp.idx(c, h, hand);
                    let mut sum_cur = 0.0;
                    for cur in 0..7 {
                        legal_actions(mdp, c, h, hand, cur, &mut acts);
                        let mut best = f64::NEG_INFINITY;
                        for &(nc, nhand, dug) in &acts {
                            let v = if dug {
                                let mut es = 0.0;
                                for nh in 0..w {
                                    if nh != h { es += j[mdp.idx(nc, nh, nhand)]; }
                                }
                                1.0 + es * inv_wm1
                            } else {
                                j[mdp.idx(nc, h, nhand)]
                            };
                            if v > best { best = v; }
                        }
                        sum_cur += best;
                    }
                    let tv = sum_cur / 7.0;
                    let d = tv - j[s];
                    if d < min_d { min_d = d; }
                    if d > max_d { max_d = d; }
                    j_new[s] = tv;
                    if s == ref_s { ref_val = tv; }
                }
            }
        }
        rho = ref_val;
        for v in &mut j_new { *v -= ref_val; }
        std::mem::swap(&mut j, &mut j_new);
        if max_d - min_d < 1e-11 && iter > 10 {
            break;
        }
    }
    (rho, j)
}

/// TRUE two-sided risk-sensitive RVI for E[exp(beta * D_B)]:
/// - If beta > 0 (risk-seeking fast tail): MAX over actions (maximize E[exp(beta D_B)]).
/// - If beta < 0 (risk-averse slow-tail minimization): MIN over actions (minimize E[exp(beta D_B)],
///   which MAXIMIZES certainty equivalent (1/beta) * log E[exp(beta D_B)]!).
fn solve_risk_sensitive_twosided(mdp: &ExactMdp, beta: f64) -> (f64, Vec<f64>) {
    assert!(beta != 0.0);
    let maximize = beta > 0.0;
    let n = mdp.n_states();
    let w = mdp.w;
    let ln7 = 7.0f64.ln();
    let ln_wm1 = ((w - 1) as f64).ln();
    let mut u = vec![0.0f64; n];
    let mut u_new = vec![0.0f64; n];
    let mut acts = Vec::with_capacity(64);
    let ref_s = mdp.idx(0, 0, 0);
    let mut lambda = 0.0;
    let mut cur_vals = [0.0f64; 7];
    let mut nh_vals = vec![0.0f64; w];

    for iter in 0..15_000 {
        let mut min_d = f64::INFINITY;
        let mut max_d = f64::NEG_INFINITY;
        let mut ref_val = 0.0;
        for c in 0..mdp.n_caps {
            for h in 0..w {
                for hand in 0..7 {
                    let s = mdp.idx(c, h, hand);
                    for cur in 0..7 {
                        legal_actions(mdp, c, h, hand, cur, &mut acts);
                        let mut best = if maximize { f64::NEG_INFINITY } else { f64::INFINITY };
                        for &(nc, nhand, dug) in &acts {
                            let v = if dug {
                                let mut cnt = 0usize;
                                for nh in 0..w {
                                    if nh != h {
                                        nh_vals[cnt] = u[mdp.idx(nc, nh, nhand)];
                                        cnt += 1;
                                    }
                                }
                                beta + log_mean_exp(&nh_vals[..cnt], ln_wm1)
                            } else {
                                u[mdp.idx(nc, h, nhand)]
                            };
                            if (maximize && v > best) || (!maximize && v < best) {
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
                    if s == ref_s { ref_val = tv; }
                }
            }
        }
        lambda = ref_val;
        for v in &mut u_new { *v -= ref_val; }
        std::mem::swap(&mut u, &mut u_new);
        if max_d - min_d < 1e-13 && iter > 20 {
            break;
        }
    }
    (lambda, u)
}

type Policy = Vec<Vec<Vec<[(usize, usize, bool); 7]>>>;

fn extract_policy_avg(mdp: &ExactMdp, j: &[f64]) -> Policy {
    let w = mdp.w;
    let inv_wm1 = 1.0 / (w - 1) as f64;
    let mut acts = Vec::with_capacity(64);
    (0..mdp.n_caps).map(|c| {
        (0..w).map(|h| {
            (0..7).map(|hand| {
                let mut by_cur = [(0, 0, false); 7];
                for cur in 0..7 {
                    legal_actions(mdp, c, h, hand, cur, &mut acts);
                    let mut best = f64::NEG_INFINITY;
                    let mut mv = acts[0];
                    for &(nc, nhand, dug) in &acts {
                        let v = if dug {
                            let mut es = 0.0;
                            for nh in 0..w {
                                if nh != h { es += j[mdp.idx(nc, nh, nhand)]; }
                            }
                            1.0 + es * inv_wm1
                        } else {
                            j[mdp.idx(nc, h, nhand)]
                        };
                        if v > best { best = v; mv = (nc, nhand, dug); }
                    }
                    by_cur[cur] = mv;
                }
                by_cur
            }).collect()
        }).collect()
    }).collect()
}

fn extract_policy_rs(mdp: &ExactMdp, u: &[f64], beta: f64) -> Policy {
    let maximize = beta > 0.0;
    let w = mdp.w;
    let ln_wm1 = ((w - 1) as f64).ln();
    let mut nh_vals = vec![0.0f64; w];
    let mut acts = Vec::with_capacity(64);
    (0..mdp.n_caps).map(|c| {
        (0..w).map(|h| {
            (0..7).map(|hand| {
                let mut by_cur = [(0, 0, false); 7];
                for cur in 0..7 {
                    legal_actions(mdp, c, h, hand, cur, &mut acts);
                    let mut best = if maximize { f64::NEG_INFINITY } else { f64::INFINITY };
                    let mut mv = acts[0];
                    for &(nc, nhand, dug) in &acts {
                        let v = if dug {
                            let mut cnt = 0usize;
                            for nh in 0..w {
                                if nh != h { nh_vals[cnt] = u[mdp.idx(nc, nh, nhand)]; cnt += 1; }
                            }
                            beta + log_mean_exp(&nh_vals[..cnt], ln_wm1)
                        } else {
                            u[mdp.idx(nc, h, nhand)]
                        };
                        if (maximize && v > best) || (!maximize && v < best) {
                            best = v;
                            mv = (nc, nhand, dug);
                        }
                    }
                    by_cur[cur] = mv;
                }
                by_cur
            }).collect()
        }).collect()
    }).collect()
}

/// Exact DP evaluation of Pr(D_B >= R) for a fixed stationary policy starting at (c=0, h=0, hand=0).
fn eval_policy_tail_prob(mdp: &ExactMdp, pol: &Policy, r_target: usize, b_max: usize) -> Vec<f64> {
    let n = mdp.n_states();
    let w = mdp.w;
    let inv_wm1 = 1.0 / (w - 1) as f64;
    // dp[r][s] = Pr(D_b >= r | start s), computed backwards in b -> forward in b_rem
    let stride = r_target + 1;
    let mut dp = vec![0.0f64; n * stride];
    let mut dp_new = vec![0.0f64; n * stride];
    for s in 0..n {
        dp[s * stride] = 1.0; // r == 0 always satisfied
    }
    let start_s = mdp.idx(0, 0, 0);
    let mut out = vec![0.0f64; b_max + 1];
    for b in 1..=b_max {
        for c in 0..mdp.n_caps {
            for h in 0..w {
                for hand in 0..7 {
                    let s = mdp.idx(c, h, hand);
                    dp_new[s * stride] = 1.0;
                    for r in 1..=r_target {
                        let mut sum = 0.0;
                        for cur in 0..7 {
                            let (nc, nhand, dug) = pol[c][h][hand][cur];
                            if dug {
                                let nr = r - 1;
                                let mut es = 0.0;
                                for nh in 0..w {
                                    if nh != h {
                                        es += dp[mdp.idx(nc, nh, nhand) * stride + nr];
                                    }
                                }
                                sum += es * inv_wm1;
                            } else {
                                sum += dp[mdp.idx(nc, h, nhand) * stride + r];
                            }
                        }
                        dp_new[s * stride + r] = sum / 7.0;
                    }
                }
            }
        }
        std::mem::swap(&mut dp, &mut dp_new);
        out[b] = dp[start_s * stride + r_target];
    }
    out
}

/// Verify exact stationary throughput (digs/piece) of a policy via simulation (200k locks).
fn measure_policy_throughput(mdp: &ExactMdp, pol: &Policy, steps: usize) -> f64 {
    let mut rng = Rng(0xABCD_1234_5678_9EF0);
    let (mut c, mut h, mut hand, mut digs) = (0usize, 0usize, 0usize, 0usize);
    for _ in 0..steps {
        let cur = rng.gen_usize(7);
        let (nc, nhand, dug) = pol[c][h][hand][cur];
        if dug {
            digs += 1;
            let mut nh = rng.gen_usize(mdp.w - 1);
            if nh >= h { nh += 1; }
            h = nh;
        }
        c = nc;
        hand = nhand;
    }
    digs as f64 / steps as f64
}

/// Exact expectation of W_{rem}(next_state) over random (cur, nh) given post-action (nc, nhand, dug, prev_h).
/// Here W_k(c, h, hand) = exp(u[idx(c, h, hand)] + k * lambda).
/// Returns (e_w_after_next_cur, W_k_fn).
fn eval_rs_dual_step(
    mdp: &ExactMdp,
    u: &[f64],
    lambda: f64,
    beta: f64,
    k_rem: usize,
    c: usize,
    h: usize,
    hand: usize,
    cur: usize,
    world_seq: &[(usize, usize)], // (future_cur, future_nh_idx in 0..w-1) length == k_rem
    depth: usize,
    cum_beta_d: f64,
    cum_mart: f64,
    maximize: bool,
) -> f64 {
    let w_val = |cc: usize, hh: usize, hd: usize, rem_k: usize| -> f64 {
        (u[mdp.idx(cc, hh, hd)] + (rem_k as f64) * lambda).exp()
    };
    let mut acts = Vec::with_capacity(32);
    legal_actions(mdp, c, h, hand, cur, &mut acts);
    let mut best = if maximize { f64::NEG_INFINITY } else { f64::INFINITY };
    let inv_wm1 = 1.0 / (mdp.w - 1) as f64;

    for &(nc, nhand, dug) in &acts {
        let new_l = cum_beta_d + if dug { beta } else { 0.0 };
        let scale = new_l.exp();
        let next_rem = k_rem - 1;
        let val = if next_rem == 0 {
            // Terminal step: W_0(nc, nh, nhand) = exp(u(nc, nh, nhand))
            let (nh, e_w) = if dug {
                let mut r_nh = world_seq[depth].1;
                if r_nh >= h { r_nh += 1; }
                let mut es = 0.0;
                for hh in 0..mdp.w {
                    if hh != h { es += w_val(nc, hh, nhand, 0); }
                }
                (r_nh, es * inv_wm1)
            } else {
                (h, w_val(nc, h, nhand, 0))
            };
            let w_actual = w_val(nc, nh, nhand, 0);
            let z_step = scale * (w_actual - e_w);
            scale * w_actual - (cum_mart + z_step)
        } else {
            // Step to next piece `ncur` and next hole `nh`:
            let (nh, ncur) = if dug {
                let mut r_nh = world_seq[depth].1;
                if r_nh >= h { r_nh += 1; }
                (r_nh, world_seq[depth].0)
            } else {
                (h, world_seq[depth].0)
            };
            // Exact conditional expectation of W_{next_rem}(nc, nh', nhand) over (nh' != h) BEFORE revealing (nh', ncur)!
            // Because W_k is defined on pre-cur state (c, h, hand), E[W_{next_rem}] only averages over nh' != h!
            let e_w = if dug {
                let mut es = 0.0;
                for hh in 0..mdp.w {
                    if hh != h { es += w_val(nc, hh, nhand, next_rem); }
                }
                es * inv_wm1
            } else {
                w_val(nc, h, nhand, next_rem)
            };
            let w_actual = w_val(nc, nh, nhand, next_rem);
            let _ = w_actual;
            // Notice: at step depth, revealing `ncur` ALSO yields a martingale term relative to the
            // optimal pre-cur Bellman value! Let `v_post(s, ncur) = max/min_a ...`
            // Wait: to keep strong duality EXACT, the penalty must be:
            //   e^{L_{t+1}} * (v_post(s_{t+1}, ncur) - E_{ncur}[v_post(s_{t+1}, ncur)])
            //   + e^{L_{t+1}} * (W_{next_rem}(s_{t+1}) - E_{nh}[W_{next_rem}(s_{t+1})])
            // Note E_{ncur}[v_post(s_{t+1}, ncur)] == W_{next_rem}(s_{t+1}) identically!
            // So the TWO terms telescope cleanly to:
            //   e^{L_{t+1}} * (v_post(s_{t+1}, ncur) - E_{nh}[W_{next_rem}(s_{t+1})])!
            let v_post_actual = {
                let mut nacts = Vec::with_capacity(32);
                legal_actions(mdp, nc, nh, nhand, ncur, &mut nacts);
                let mut bv = if maximize { f64::NEG_INFINITY } else { f64::INFINITY };
                for &(nnc, nnhand, ndug) in &nacts {
                    let ew2 = if ndug {
                        let mut es = 0.0;
                        for hh in 0..mdp.w {
                            if hh != nh { es += w_val(nnc, hh, nnhand, next_rem - 1); }
                        }
                        (beta).exp() * es * inv_wm1
                    } else {
                        w_val(nnc, nh, nnhand, next_rem - 1)
                    };
                    if (maximize && ew2 > bv) || (!maximize && ew2 < bv) { bv = ew2; }
                }
                bv
            };
            let z_full = scale * (v_post_actual - e_w);
            eval_rs_dual_step(
                mdp, u, lambda, beta, next_rem, nc, nh, nhand, ncur,
                world_seq, depth + 1, new_l, cum_mart + z_full, maximize,
            )
        };
        if (maximize && val > best) || (!maximize && val < best) {
            best = val;
        }
    }
    best
}

/// Exact verification of Risk-Sensitive Multiplicative Martingale Duality:
/// (a) max |E[Z_step]| < 1e-12 across random states for both beta = +1.0 and beta = -0.5.
/// (b) Strong duality: exact expectation over ALL (nh, ncur) outcomes at H=2 and H=3 equals W_H*(s0, cur0).
fn verify_rs_martingale_and_strong_duality(mdp: &ExactMdp, u: &[f64], lambda: f64, beta: f64) -> (f64, f64) {
    let maximize = beta > 0.0;
    let w = mdp.w;
    let inv_wm1 = 1.0 / (w - 1) as f64;
    let w_val = |cc: usize, hh: usize, hd: usize, rem_k: usize| -> f64 {
        (u[mdp.idx(cc, hh, hd)] + (rem_k as f64) * lambda).exp()
    };
    let v_post = |cc: usize, hh: usize, hd: usize, cur: usize, rem_k: usize| -> f64 {
        if rem_k == 0 {
            return w_val(cc, hh, hd, 0);
        }
        let mut acts = Vec::with_capacity(32);
        legal_actions(mdp, cc, hh, hd, cur, &mut acts);
        let mut bv = if maximize { f64::NEG_INFINITY } else { f64::INFINITY };
        for &(nc, nhand, dug) in &acts {
            let v = if dug {
                let mut es = 0.0;
                for nh in 0..w {
                    if nh != hh { es += w_val(nc, nh, nhand, rem_k - 1); }
                }
                beta.exp() * es * inv_wm1
            } else {
                w_val(nc, hh, nhand, rem_k - 1)
            };
            if (maximize && v > bv) || (!maximize && v < bv) { bv = v; }
        }
        bv
    };

    // (a) Check zero-mean martingale property on 50 states
    let mut rng = Rng(0x55AA_1122_3344_7788);
    let mut max_mg_rel = 0.0f64;
    let mut acts = Vec::with_capacity(32);
    for _ in 0..50 {
        let c = rng.gen_usize(mdp.n_normal_caps);
        let h = rng.gen_usize(w);
        let hand = rng.gen_usize(7);
        let cur = rng.gen_usize(7);
        legal_actions(mdp, c, h, hand, cur, &mut acts);
        for &(nc, nhand, dug) in &acts {
            let e_w = if dug {
                let mut es = 0.0;
                for nh in 0..w {
                    if nh != h { es += w_val(nc, nh, nhand, 2); }
                }
                es * inv_wm1
            } else {
                w_val(nc, h, nhand, 2)
            };
            let mut sum = 0.0;
            let mut cnt = 0usize;
            if dug {
                for nh in 0..w {
                    if nh == h { continue; }
                    for ncur in 0..7 {
                        sum += v_post(nc, nh, nhand, ncur, 2) - e_w;
                        cnt += 1;
                    }
                }
            } else {
                for ncur in 0..7 {
                    sum += v_post(nc, h, nhand, ncur, 2) - e_w;
                    cnt += 1;
                }
            }
            let rel = (sum / cnt as f64).abs() / e_w.max(1e-12);
            if rel > max_mg_rel { max_mg_rel = rel; }
        }
    }

    // (b) Check EXACT strong duality at H=3 over ALL (7 * 3)^2 = 441 exact future trajectories on 20 states!
    let mut max_dual_rel = 0.0f64;
    for _ in 0..20 {
        let c0 = rng.gen_usize(mdp.n_normal_caps);
        let h0 = rng.gen_usize(w);
        let hand0 = rng.gen_usize(7);
        let cur0 = rng.gen_usize(7);
        let exact_val = v_post(c0, h0, hand0, cur0, 3);
        let mut total = 0.0;
        let mut count = 0usize;
        // Enumerate all pairs of (cur1, nh_idx1) and (cur2, nh_idx2)
        for cur1 in 0..7 {
            for nh1 in 0..(w - 1) {
                for cur2 in 0..7 {
                    for nh2 in 0..(w - 1) {
                        let seq = [(cur1, nh1), (cur2, nh2), (0, 0)];
                        total += eval_rs_dual_step(mdp, u, lambda, beta, 3, c0, h0, hand0, cur0, &seq, 0, 0.0, 0.0, maximize);
                        count += 1;
                    }
                }
            }
        }
        let dual_val = total / count as f64;
        let rel = (dual_val - exact_val).abs() / exact_val.max(1e-12);
        if rel > max_dual_rel { max_dual_rel = rel; }
    }
    (max_mg_rel, max_dual_rel)
}

/// Evaluate recursive H-step risk-sensitive PIMC (dual=false) or Dual-PIMC (dual=true) with optional Gaussian noise on value vector.
/// For beta == 0, uses additive objective (maximize sum d + j_hat).
/// For beta != 0, uses multiplicative objective (exp(beta sum d) * exp(u_hat) - Z_H^RS).
fn eval_world_branch(
    mdp: &ExactMdp,
    val_vec: &[f64],
    lambda_or_rho: f64,
    beta: f64,
    dual: bool,
    rem_k: usize,
    c: usize,
    h: usize,
    hand: usize,
    cur: usize,
    world_seq: &[(usize, usize)],
    depth: usize,
    cum_d: f64,
    cum_mart: f64,
) -> f64 {
    let maximize = beta >= 0.0;
    let w = mdp.w;
    let inv_wm1 = 1.0 / (w - 1) as f64;
    let mut acts = Vec::with_capacity(32);
    legal_actions(mdp, c, h, hand, cur, &mut acts);
    let mut best = if maximize { f64::NEG_INFINITY } else { f64::INFINITY };

    if beta == 0.0 {
        for &(nc, nhand, dug) in &acts {
            let new_d = cum_d + if dug { 1.0 } else { 0.0 };
            let next_rem = rem_k - 1;
            let val = if next_rem == 0 {
                let nh = if dug {
                    let mut r_nh = world_seq[depth].1;
                    if r_nh >= h { r_nh += 1; }
                    r_nh
                } else { h };
                let v_act = val_vec[mdp.idx(nc, nh, nhand)];
                let z = if dual {
                    let ev = if dug {
                        let mut es = 0.0;
                        for hh in 0..w { if hh != h { es += val_vec[mdp.idx(nc, hh, nhand)]; } }
                        es * inv_wm1
                    } else { v_act };
                    v_act - ev
                } else { 0.0 };
                new_d + v_act - (cum_mart + z)
            } else {
                let (nh, ncur) = (
                    if dug {
                        let mut r_nh = world_seq[depth].1;
                        if r_nh >= h { r_nh += 1; }
                        r_nh
                    } else { h },
                    world_seq[depth].0,
                );
                let z = if dual {
                    let ev = if dug {
                        let mut es = 0.0;
                        for hh in 0..w { if hh != h { es += val_vec[mdp.idx(nc, hh, nhand)] + (next_rem as f64) * lambda_or_rho; } }
                        es * inv_wm1
                    } else { val_vec[mdp.idx(nc, h, nhand)] + (next_rem as f64) * lambda_or_rho };
                    let mut nacts = Vec::with_capacity(32);
                    legal_actions(mdp, nc, nh, nhand, ncur, &mut nacts);
                    let mut bv = f64::NEG_INFINITY;
                    for &(nnc, nnhand, ndug) in &nacts {
                        let v2 = if ndug {
                            let mut es = 0.0;
                            for hh in 0..w { if hh != nh { es += val_vec[mdp.idx(nnc, hh, nnhand)]; } }
                            1.0 + es * inv_wm1 + ((next_rem - 1) as f64) * lambda_or_rho
                        } else {
                            val_vec[mdp.idx(nnc, nh, nnhand)] + ((next_rem - 1) as f64) * lambda_or_rho
                        };
                        if v2 > bv { bv = v2; }
                    }
                    bv - ev
                } else { 0.0 };
                eval_world_branch(mdp, val_vec, lambda_or_rho, 0.0, dual, next_rem, nc, nh, nhand, ncur, world_seq, depth + 1, new_d, cum_mart + z)
            };
            if val > best { best = val; }
        }
        return best;
    }

    // Multiplicative risk-sensitive branch (beta != 0)
    let w_val = |cc: usize, hh: usize, hd: usize, rk: usize| -> f64 {
        (val_vec[mdp.idx(cc, hh, hd)] + (rk as f64) * lambda_or_rho).exp()
    };
    for &(nc, nhand, dug) in &acts {
        let new_d = cum_d + if dug { 1.0 } else { 0.0 };
        let scale = (beta * new_d).exp();
        let next_rem = rem_k - 1;
        let val = if next_rem == 0 {
            let nh = if dug {
                let mut r_nh = world_seq[depth].1;
                if r_nh >= h { r_nh += 1; }
                r_nh
            } else { h };
            let w_act = w_val(nc, nh, nhand, 0);
            let z = if dual {
                let ew = if dug {
                    let mut es = 0.0;
                    for hh in 0..w { if hh != h { es += w_val(nc, hh, nhand, 0); } }
                    es * inv_wm1
                } else { w_act };
                scale * (w_act - ew)
            } else { 0.0 };
            scale * w_act - (cum_mart + z)
        } else {
            let nh = if dug {
                let mut r_nh = world_seq[depth].1;
                if r_nh >= h { r_nh += 1; }
                r_nh
            } else { h };
            let ncur = world_seq[depth].0;
            let z = if dual {
                let ew = if dug {
                    let mut es = 0.0;
                    for hh in 0..w { if hh != h { es += w_val(nc, hh, nhand, next_rem); } }
                    es * inv_wm1
                } else { w_val(nc, h, nhand, next_rem) };
                let mut nacts = Vec::with_capacity(32);
                legal_actions(mdp, nc, nh, nhand, ncur, &mut nacts);
                let mut bv = if maximize { f64::NEG_INFINITY } else { f64::INFINITY };
                for &(nnc, nnhand, ndug) in &nacts {
                    let ew2 = if ndug {
                        let mut es = 0.0;
                        for hh in 0..w { if hh != nh { es += w_val(nnc, hh, nnhand, next_rem - 1); } }
                        beta.exp() * es * inv_wm1
                    } else {
                        w_val(nnc, nh, nnhand, next_rem - 1)
                    };
                    if (maximize && ew2 > bv) || (!maximize && ew2 < bv) { bv = ew2; }
                }
                scale * (bv - ew)
            } else { 0.0 };
            eval_world_branch(mdp, val_vec, lambda_or_rho, beta, dual, next_rem, nc, nh, nhand, ncur, world_seq, depth + 1, new_d, cum_mart + z)
        };
        if (maximize && val > best) || (!maximize && val < best) {
            best = val;
        }
    }
    best
}

/// Choose root action using H-step PIMC or Dual-PIMC (exact enumeration of 1st reveal for H=2, 16 MC worlds for H>=3).
fn choose_action_rf(
    mdp: &ExactMdp,
    val_vec: &[f64],
    lambda_or_rho: f64,
    beta: f64,
    dual: bool,
    horizon: usize,
    c: usize,
    h: usize,
    hand: usize,
    cur: usize,
    rng: &mut Rng,
) -> (usize, usize, bool) {
    let maximize = beta >= 0.0;
    let w = mdp.w;
    let inv_wm1 = 1.0 / (w - 1) as f64;
    let mut acts = Vec::with_capacity(32);
    legal_actions(mdp, c, h, hand, cur, &mut acts);
    if acts.len() == 1 || horizon == 1 {
        let mut best = if maximize { f64::NEG_INFINITY } else { f64::INFINITY };
        let mut mv = acts[0];
        for &(nc, nhand, dug) in &acts {
            let v = if beta == 0.0 {
                if dug {
                    let mut es = 0.0;
                    for hh in 0..w { if hh != h { es += val_vec[mdp.idx(nc, hh, nhand)]; } }
                    1.0 + es * inv_wm1
                } else { val_vec[mdp.idx(nc, h, nhand)] }
            } else {
                if dug {
                    let mut es = 0.0;
                    for hh in 0..w { if hh != h { es += val_vec[mdp.idx(nc, hh, nhand)].exp(); } }
                    beta.exp() * es * inv_wm1
                } else { val_vec[mdp.idx(nc, h, nhand)].exp() }
            };
            if (maximize && v > best) || (!maximize && v < best) { best = v; mv = (nc, nhand, dug); }
        }
        return mv;
    }

    // Generate worlds (length == horizon so terminal dig at depth = horizon - 1 has a hole index)
    let mut worlds: Vec<Vec<(usize, usize)>> = Vec::new();
    if horizon == 2 {
        // Exact enumeration of all 7 * (w - 1) * (w - 1) = 63 2-step outcomes (zero MC variance!)
        for ncur in 0..7 {
            for r_nh0 in 0..(w - 1) {
                for r_nh1 in 0..(w - 1) {
                    worlds.push(vec![(ncur, r_nh0), (0, r_nh1)]);
                }
            }
        }
    } else {
        for _ in 0..16 {
            let seq: Vec<(usize, usize)> = (0..horizon)
                .map(|_| (rng.gen_usize(7), rng.gen_usize(w - 1)))
                .collect();
            worlds.push(seq);
        }
    }

    let mut best = if maximize { f64::NEG_INFINITY } else { f64::INFINITY };
    let mut mv = acts[0];
    let n_worlds = worlds.len() as f64;
    let rem_k = horizon - 1;

    for &(nc, nhand, dug) in &acts {
        let d0 = if dug { 1.0 } else { 0.0 };
        let mut sum = 0.0;
        for ws in &worlds {
            let (nh, ncur) = (
                if dug {
                    let mut r_nh = ws[0].1;
                    if r_nh >= h { r_nh += 1; }
                    r_nh
                } else { h },
                ws[0].0,
            );
            let z0 = if dual {
                if beta == 0.0 {
                    let ev = if dug {
                        let mut es = 0.0;
                        for hh in 0..w { if hh != h { es += val_vec[mdp.idx(nc, hh, nhand)] + (rem_k as f64) * lambda_or_rho; } }
                        es * inv_wm1
                    } else { val_vec[mdp.idx(nc, h, nhand)] + (rem_k as f64) * lambda_or_rho };
                    let mut nacts = Vec::with_capacity(32);
                    legal_actions(mdp, nc, nh, nhand, ncur, &mut nacts);
                    let mut bv = f64::NEG_INFINITY;
                    for &(nnc, nnhand, ndug) in &nacts {
                        let v2 = if ndug {
                            let mut es = 0.0;
                            for hh in 0..w { if hh != nh { es += val_vec[mdp.idx(nnc, hh, nnhand)]; } }
                            1.0 + es * inv_wm1 + ((rem_k - 1) as f64) * lambda_or_rho
                        } else {
                            val_vec[mdp.idx(nnc, nh, nnhand)] + ((rem_k - 1) as f64) * lambda_or_rho
                        };
                        if v2 > bv { bv = v2; }
                    }
                    bv - ev
                } else {
                    let w_val = |cc: usize, hh: usize, hd: usize, rk: usize| -> f64 {
                        (val_vec[mdp.idx(cc, hh, hd)] + (rk as f64) * lambda_or_rho).exp()
                    };
                    let ew = if dug {
                        let mut es = 0.0;
                        for hh in 0..w { if hh != h { es += w_val(nc, hh, nhand, rem_k); } }
                        es * inv_wm1
                    } else { w_val(nc, h, nhand, rem_k) };
                    let mut nacts = Vec::with_capacity(32);
                    legal_actions(mdp, nc, nh, nhand, ncur, &mut nacts);
                    let mut bv = if maximize { f64::NEG_INFINITY } else { f64::INFINITY };
                    for &(nnc, nnhand, ndug) in &nacts {
                        let ew2 = if ndug {
                            let mut es = 0.0;
                            for hh in 0..w { if hh != nh { es += w_val(nnc, hh, nnhand, rem_k - 1); } }
                            beta.exp() * es * inv_wm1
                        } else { w_val(nnc, nh, nnhand, rem_k - 1) };
                        if (maximize && ew2 > bv) || (!maximize && ew2 < bv) { bv = ew2; }
                    }
                    (beta * d0).exp() * (bv - ew)
                }
            } else { 0.0 };
            sum += eval_world_branch(mdp, val_vec, lambda_or_rho, beta, dual, rem_k, nc, nh, nhand, ncur, ws, 1, d0, z0);
        }
        let score = sum / n_worlds;
        if (maximize && score > best) || (!maximize && score < best) {
            best = score;
            mv = (nc, nhand, dug);
        }
    }
    mv
}

fn main() {
    let t0 = Instant::now();
    let orients = build_piece_orients();
    let mdp = build_recovery_mdp(W_DEF, H_DEF, &orients);
    println!("Built exact (W={W_DEF}, H={H_DEF}, K_reset={K_RESET}) MDP: normal_caps={}, total_caps={}, states={}",
        mdp.n_normal_caps, mdp.n_caps, mdp.n_states());

    // 1. Average-optimal baseline
    let (rho0, j0) = solve_avg_dig_k0(&mdp);
    let pol0 = extract_policy_avg(&mdp, &j0);
    println!("MeanOpt (beta=0): rho={rho0:.6} (E[pcs/line]={:.6})", 1.0 / rho0);

    // 2. Complete TWO-SIDED Controlled SCGF (beta in [-1.5, +2.0])
    let betas: Vec<f64> = vec![
        -1.5, -1.2, -1.0, -0.8, -0.6, -0.5, -0.4, -0.2, -0.1, 0.0,
        0.1, 0.2, 0.4, 0.5, 0.6, 0.8, 1.0, 1.2, 1.5, 1.8, 2.0,
    ];
    let mut scgf_csv = File::create("research/neon_risk_fusion/results/rf_mdp_scgf_twosided.csv").unwrap();
    writeln!(scgf_csv, "beta,operator,lambda_dig,sim_rho,sim_pcs_per_line").unwrap();
    let mut u_map: HashMap<i32, (f64, Vec<f64>, Policy)> = HashMap::new();
    println!("\n=== Two-Sided Controlled SCGF (No Stalling Collapse!) ===");
    for &b in &betas {
        let key = (b * 100.0).round() as i32;
        if b == 0.0 {
            let sr = measure_policy_throughput(&mdp, &pol0, 200_000);
            writeln!(scgf_csv, "{b:+.2},avg,0.00000000,{sr:.6},{:.6}", 1.0 / sr).unwrap();
            println!("  beta={b:+.2} [avg]: lambda=0.000000  sim_rho={sr:.5}  sim_pcs/line={:.4}", 1.0 / sr);
            u_map.insert(0, (rho0, j0.clone(), pol0.clone()));
        } else {
            let (lam, u) = solve_risk_sensitive_twosided(&mdp, b);
            let pol = extract_policy_rs(&mdp, &u, b);
            let sr = measure_policy_throughput(&mdp, &pol, 200_000);
            let op = if b > 0.0 { "max" } else { "min" };
            writeln!(scgf_csv, "{b:+.2},{op},{lam:.8},{sr:.6},{:.6}", 1.0 / sr).unwrap();
            println!("  beta={b:+.2} [{op}]: lambda={lam:+.6}  sim_rho={sr:.5}  sim_pcs/line={:.4}", 1.0 / sr);
            assert!(sr > 0.05, "unexpected stalling collapse at beta={b}!");
            u_map.insert(key, (lam, u, pol));
        }
    }

    // 3. Exact Risk-Sensitive Multiplicative Martingale & Strong Duality Checks
    let (lam_p10, u_p10, _) = &u_map[&100];
    let (lam_m05, u_m05, _) = &u_map[&-50];
    let (mg_err_p10, dual_err_p10) = verify_rs_martingale_and_strong_duality(&mdp, u_p10, *lam_p10, 1.0);
    let (mg_err_m05, dual_err_m05) = verify_rs_martingale_and_strong_duality(&mdp, u_m05, *lam_m05, -0.5);
    println!("\n=== Exact Risk-Sensitive Multiplicative Martingale Duality Checks (H=3) ===");
    println!("  beta=+1.0 [max]: max_rel_|E[Z]|={mg_err_p10:.3e} | max_rel_dual_err={dual_err_p10:.3e}");
    println!("  beta=-0.5 [min]: max_rel_|E[Z]|={mg_err_m05:.3e} | max_rel_dual_err={dual_err_m05:.3e}");
    assert!(mg_err_p10 < 1e-12 && mg_err_m05 < 1e-12);
    assert!(dual_err_p10 < 1e-10 && dual_err_m05 < 1e-10);

    // 4. Exact Two-Sided Tail Evaluation (Fast-tail Pr(D_B >= 25) AND Slow-tail failure Pr(D_B < 25))
    let pols_eval: Vec<(&str, &Policy)> = vec![
        ("averse_m1.0", &u_map[&-100].2),
        ("averse_m0.5", &u_map[&-50].2),
        ("mean_opt", &pol0),
        ("seek_p1.0", &u_map[&100].2),
        ("seek_p1.8", &u_map[&180].2),
    ];
    let mut tail_csv = File::create("research/neon_risk_fusion/results/rf_mdp_tail_eval.csv").unwrap();
    writeln!(tail_csv, "regime,B,policy,prob_success_ge25,prob_fail_lt25").unwrap();
    let max_b = 140usize;
    let curves: Vec<Vec<f64>> = pols_eval.iter().map(|(_, p)| eval_policy_tail_prob(&mdp, p, 25, max_b)).collect();
    println!("\n=== Exact Two-Sided Tail Evaluation (R=25) ===");
    println!("Fast-Tail Pr(D_B >= 25):");
    for &b in &[30usize, 32, 34, 36, 40, 48] {
        print!("  B={b:3}:");
        for (i, (nm, _)) in pols_eval.iter().enumerate() {
            let ps = curves[i][b];
            writeln!(tail_csv, "fast,{b},{nm},{ps:.10e},{:.10e}", 1.0 - ps).unwrap();
            print!("  {nm}={ps:.3e}");
        }
        println!();
    }
    println!("Slow-Tail Failure Pr(D_B < 25):");
    for &b in &[105usize, 115, 125, 135] {
        print!("  B={b:3}:");
        for (i, (nm, _)) in pols_eval.iter().enumerate() {
            let pf = 1.0 - curves[i][b];
            writeln!(tail_csv, "slow,{b},{nm},{:.10e},{pf:.10e}", curves[i][b]).unwrap();
            print!("  {nm}={pf:.3e}");
        }
        println!();
    }

    // 5. Quantify Risk-Fusion Amplification: Tilted-PIMC vs Tilted-Dual-PIMC
    let mut rf_csv = File::create("research/neon_risk_fusion/results/rf_mdp_risk_fusion.csv").unwrap();
    writeln!(rf_csv, "beta,sigma,horizon,mode,mean_pcs_per_line,se_pcs_per_line,sd_ep_pcs,p5_ep_pcs,p95_ep_pcs,min_ep_pcs,max_ep_pcs").unwrap();
    println!("\n=== Risk-Fusion Amplification: Tilted-PIMC vs Tilted-Dual-PIMC (150 ep x 25L) ===");
    let test_betas = [-0.5f64, 0.0, 0.8, 1.5];
    let test_sigmas = [0.0f64, 0.15, 0.35];
    let test_horizons = [1usize, 2, 3, 4];
    let episodes = 150usize;
    let lines_per_ep = 25usize;

    // Also compute exact H=2 stationary DP tail comparison for sigma=0!
    let mut h2_dp_rows = Vec::new();
    for &beta in &test_betas {
        let key = (beta * 100.0).round() as i32;
        let (lr, base_vec, _) = &u_map[&key];
        for &dual in &[false, true] {
            let mut rng_d = Rng(0x1111);
            let pol_h2: Policy = (0..mdp.n_caps).map(|c| {
                (0..mdp.w).map(|h| {
                    (0..7).map(|hand| {
                        let mut by_cur = [(0, 0, false); 7];
                        for cur in 0..7 {
                            by_cur[cur] = choose_action_rf(&mdp, base_vec, *lr, beta, dual, 2, c, h, hand, cur, &mut rng_d);
                        }
                        by_cur
                    }).collect()
                }).collect()
            }).collect();
            let cv = eval_policy_tail_prob(&mdp, &pol_h2, 25, 130);
            let sr = measure_policy_throughput(&mdp, &pol_h2, 150_000);
            h2_dp_rows.push(serde_json::json!({
                "beta": beta,
                "mode": if dual { "tilted_dual_pimc" } else { "tilted_pimc" },
                "sim_pcs_per_line": 1.0 / sr,
                "p_fast_b30": cv[30],
                "p_fast_b36": cv[36],
                "p_fast_b40": cv[40],
                "p_slow_fail_b115": 1.0 - cv[115],
            }));
            println!("  [EXACT H=2 DP] beta={beta:+.1} {:16}: pcs/line={:.4} | P(D30>=25)={:.3e} | P(D36>=25)={:.3e} | P(D115<25)={:.3e}",
                if dual { "tilted_dual_pimc" } else { "tilted_pimc" }, 1.0 / sr, cv[30], cv[36], 1.0 - cv[115]);
        }
    }

    for &beta in &test_betas {
        let key = (beta * 100.0).round() as i32;
        let (lr, base_vec, _) = &u_map[&key];
        for &sigma in &test_sigmas {
            let mut nrng = Rng(0xDEAD_BEEF_u64 ^ ((sigma * 1000.0) as u64) ^ (key.unsigned_abs() as u64 * 97));
            let val_vec: Vec<f64> = base_vec.iter().map(|&v| v + sigma * nrng.gen_normal()).collect();
            for &h_len in &test_horizons {
                for &dual in &[false, true] {
                    let mut rng = Rng(0x9E37_79B9_7F4A_7C15);
                    let mut ep_pcs = Vec::with_capacity(episodes);
                    for _ in 0..episodes {
                        let (mut c, mut h, mut hand, mut dug, mut locks) = (0usize, 0usize, 0usize, 0usize, 0usize);
                        while dug < lines_per_ep && locks < 600 {
                            let cur = rng.gen_usize(7);
                            let (nc, nhand, d) = choose_action_rf(&mdp, &val_vec, *lr, beta, dual, h_len, c, h, hand, cur, &mut rng);
                            if d {
                                dug += 1;
                                let mut nh = rng.gen_usize(mdp.w - 1);
                                if nh >= h { nh += 1; }
                                h = nh;
                            }
                            c = nc;
                            hand = nhand;
                            locks += 1;
                        }
                        ep_pcs.push(locks as f64);
                    }
                    let mean_ep = ep_pcs.iter().sum::<f64>() / episodes as f64;
                    let var_ep = ep_pcs.iter().map(|x| (x - mean_ep).powi(2)).sum::<f64>() / (episodes - 1) as f64;
                    let sd_ep = var_ep.sqrt();
                    let mean_pl = mean_ep / lines_per_ep as f64;
                    let se_pl = sd_ep / (lines_per_ep as f64 * (episodes as f64).sqrt());
                    let mut s = ep_pcs.clone();
                    s.sort_by(|a, b| a.partial_cmp(b).unwrap());
                    let mode = if dual { "tilted_dual_pimc" } else { "tilted_pimc" };
                    writeln!(
                        rf_csv,
                        "{beta:+.2},{sigma:.2},{h_len},{mode},{mean_pl:.6},{se_pl:.6},{sd_ep:.4},{:.1},{:.1},{:.0},{:.0}",
                        s[(episodes as f64 * 0.05) as usize],
                        s[(episodes as f64 * 0.95) as usize],
                        s[0],
                        s[episodes - 1],
                    ).unwrap();
                    if sigma == 0.0 || h_len == 3 {
                        println!("  beta={beta:+.1} sig={sigma:.2} H={h_len} {mode:16}: {mean_pl:.4} ± {se_pl:.4} (ep SD={sd_ep:.2}, min={:.0})", s[0]);
                    }
                }
            }
        }
    }

    let summary = serde_json::json!({
        "elapsed_sec": t0.elapsed().as_secs_f64(),
        "w": W_DEF,
        "hmax": H_DEF,
        "k_reset": K_RESET,
        "n_normal_caps": mdp.n_normal_caps,
        "n_caps_with_recovery": mdp.n_caps,
        "mean_opt_rho": rho0,
        "mean_opt_pcs_per_line": 1.0 / rho0,
        "rs_duality_checks_h3": {
            "beta_p1_0_max_rel_mg_err": mg_err_p10,
            "beta_p1_0_max_rel_dual_err": dual_err_p10,
            "beta_m0_5_max_rel_mg_err": mg_err_m05,
            "beta_m0_5_max_rel_dual_err": dual_err_m05,
        },
        "exact_h2_dp_risk_fusion": h2_dp_rows,
    });
    let mut jf = File::create("research/neon_risk_fusion/results/rf_mdp_summary.json").unwrap();
    write!(jf, "{}", serde_json::to_string_pretty(&summary).unwrap()).unwrap();
    println!("\nSaved rf_mdp_summary.json & CSVs in {:.2}s", t0.elapsed().as_secs_f64());
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_rs_martingale_and_strong_duality() {
        let orients = build_piece_orients();
        let mdp = build_recovery_mdp(W_DEF, H_DEF, &orients);
        for &beta in &[1.0f64, -0.5f64] {
            let (lam, u) = solve_risk_sensitive_twosided(&mdp, beta);
            let (mg_err, dual_err) = verify_rs_martingale_and_strong_duality(&mdp, &u, lam, beta);
            assert!(mg_err < 1e-12, "beta={beta} mg_err={mg_err}");
            assert!(dual_err < 1e-10, "beta={beta} dual_err={dual_err}");
        }
    }
}
