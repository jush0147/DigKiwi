//! Research 2C: Exact average-cost Relative Value Iteration (RVI) MDP solver for the
//! idealized Clean-Reset single-layer L1 game under JstrisRounded hole stream.
//!
//! NOTE: Clean-Reset (L1 full clear -> S = 0) is NOT a lower bound on the real game
//! (proven by Theorem 2 in THEORY_P2_zh_TW.md); it is an idealized density-vs-clear
//! duality benchmark for measuring lookahead marginal value rho*(k) across k in {1, 2, 3}.
//!
//! Piece sources:
//!   (a) free_non_o : player freely chooses any non-O piece each lock (pure geometry + lookahead)
//!   (b) iid_7      : piece is drawn i.i.d. uniformly from {I,O,T,S,Z,J,L} (expectation inside Bellman)
//!
//! Output: JSON written to --out (default research/math_structure/phase2/data/duality_mdp.json).

use serde_json::{json, Value};
use std::env;
use std::fs::File;
use std::io::Write;
use std::time::Instant;

const FULL: usize = 0x3FF;
const N_MASK: usize = 1023; // 0..1022

const Q_W: [f64; 10] = [
    1.0 / 18.0,
    1.0 / 9.0,
    1.0 / 9.0,
    1.0 / 9.0,
    1.0 / 9.0,
    1.0 / 9.0,
    1.0 / 9.0,
    1.0 / 9.0,
    1.0 / 9.0,
    1.0 / 18.0,
];

#[inline]
fn k_prob(h: usize, c: usize) -> f64 {
    if c == h {
        0.0
    } else {
        Q_W[c] / (1.0 - Q_W[h])
    }
}

fn bottom_widths(p: usize) -> &'static [usize] {
    match p {
        0 => &[1, 4],    // I
        1 => &[2],       // O
        2 => &[1, 3],    // T
        3 => &[1, 2],    // S
        4 => &[1, 2],    // Z
        5 => &[1, 2, 3], // J
        6 => &[1, 2, 3], // L
        _ => unreachable!(),
    }
}

fn dig_segments(p: usize) -> &'static [(i32, i32)] {
    match p {
        0 => &[(0, 0)],                     // I
        1 => &[],                           // O
        2 => &[(-1, 0), (-1, 1), (0, 1)],   // T
        3 => &[(-1, 0)],                    // S
        4 => &[(0, 1)],                     // Z
        5 => &[(-2, 0), (0, 0)],            // J
        6 => &[(0, 0), (0, 2)],             // L
        _ => unreachable!(),
    }
}

struct MoveSet {
    low: Vec<u16>,
    dig: [Vec<u16>; 10],
}

impl MoveSet {
    fn for_piece(p: usize) -> Self {
        let mut low = Vec::new();
        for &w in bottom_widths(p) {
            let raw = (1u16 << w) - 1;
            for col in 0..=(10 - w) {
                low.push(raw << col);
            }
        }
        low.sort_unstable();
        low.dedup();
        let dig = std::array::from_fn(|h| {
            let mut v = Vec::new();
            for &(lo, hi) in dig_segments(p) {
                let c_lo = h as i32 + lo;
                let c_hi = h as i32 + hi;
                if c_lo >= 0 && c_hi < 10 {
                    let w = (c_hi - c_lo + 1) as u32;
                    let mask = (((1u16 << w) - 1) << (c_lo as u32)) as u16;
                    v.push(mask);
                }
            }
            v.sort_unstable();
            v.dedup();
            v
        });
        Self { low, dig }
    }

    fn union_non_o() -> Self {
        let mut low = Vec::new();
        let mut dig: [Vec<u16>; 10] = Default::default();
        for p in [0usize, 2, 3, 4, 5, 6] {
            let m = Self::for_piece(p);
            low.extend(m.low);
            for h in 0..10 {
                dig[h].extend(&m.dig[h]);
            }
        }
        low.sort_unstable();
        low.dedup();
        for h in 0..10 {
            dig[h].sort_unstable();
            dig[h].dedup();
        }
        Self { low, dig }
    }
}

struct HoleSpace {
    k: usize,
    tuples: Vec<[usize; 3]>,       // valid (h_0..h_{k-1}) padded with 0
    next: Vec<[(usize, f64); 9]>,  // for each tuple idx, 9 (next_tuple_idx, prob)
    k_pow: Vec<[[f64; 10]; 10]>,   // K^m for m = 1..=3
}

impl HoleSpace {
    fn new(k: usize) -> Self {
        assert!((1..=3).contains(&k));
        let mut tuples = Vec::new();
        if k == 1 {
            for h0 in 0..10 {
                tuples.push([h0, 0, 0]);
            }
        } else if k == 2 {
            for h0 in 0..10 {
                for h1 in 0..10 {
                    if h1 != h0 {
                        tuples.push([h0, h1, 0]);
                    }
                }
            }
        } else {
            for h0 in 0..10 {
                for h1 in 0..10 {
                    if h1 == h0 {
                        continue;
                    }
                    for h2 in 0..10 {
                        if h2 != h1 {
                            tuples.push([h0, h1, h2]);
                        }
                    }
                }
            }
        }
        let n_t = tuples.len();
        let mut lookup = std::collections::HashMap::with_capacity(n_t * 2);
        for (i, &t) in tuples.iter().enumerate() {
            lookup.insert(t, i);
        }
        let mut next = vec![[(0usize, 0.0f64); 9]; n_t];
        for (i, &t) in tuples.iter().enumerate() {
            let last = t[k - 1];
            let mut idx = 0;
            for hn in 0..10 {
                if hn == last {
                    continue;
                }
                let nt = match k {
                    1 => [hn, 0, 0],
                    2 => [t[1], hn, 0],
                    3 => [t[1], t[2], hn],
                    _ => unreachable!(),
                };
                next[i][idx] = (lookup[&nt], k_prob(last, hn));
                idx += 1;
            }
        }
        let mut k1 = [[0.0f64; 10]; 10];
        for i in 0..10 {
            for j in 0..10 {
                k1[i][j] = k_prob(i, j);
            }
        }
        let mut k_pow = vec![k1];
        for m in 1..3 {
            let prev = k_pow[m - 1];
            let mut cur = [[0.0f64; 10]; 10];
            for i in 0..10 {
                for mid in 0..10 {
                    for j in 0..10 {
                        cur[i][j] += prev[i][mid] * k1[mid][j];
                    }
                }
            }
            k_pow.push(cur);
        }
        Self { k, tuples, next, k_pow }
    }

    #[inline]
    fn idx(&self, hi: usize, s: usize) -> usize {
        hi * N_MASK + s
    }
}

#[inline]
fn next_mask(s: usize, seg: u16) -> usize {
    let ns = s | (seg as usize);
    if ns == FULL {
        0
    } else {
        ns
    }
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum SourceMode {
    FreeNonO,
    Iid7,
}

#[derive(Clone, Copy)]
struct Action {
    is_dig: bool,
    ns: usize,
}

#[inline]
fn best_action(
    ms: &MoveSet,
    h0: usize,
    s: usize,
    ev_nodig: &[f64], // slice of len N_MASK for current hi
    ev_dig: &[f64],   // slice of len N_MASK for current hi (already averaged over h_new!)
) -> (f64, Action) {
    // Option: high placement (keep s)
    let mut best_v = ev_nodig[s];
    let mut best_a = Action { is_dig: false, ns: s };
    let su = s as u16;
    // Low non-dig placements
    for &seg in &ms.low {
        if (su & seg) == 0 {
            let ns = next_mask(s, seg);
            let val = ev_nodig[ns];
            if val > best_v {
                best_v = val;
                best_a = Action { is_dig: false, ns };
            }
        }
    }
    // Dig placements
    if (su & (1u16 << h0)) == 0 {
        for &seg in &ms.dig[h0] {
            if (su & seg) == 0 {
                let ns = next_mask(s, seg);
                let val = 1.0 + ev_dig[ns];
                if val > best_v {
                    best_v = val;
                    best_a = Action { is_dig: true, ns };
                }
            }
        }
    }
    (best_v, best_a)
}

fn solve(k: usize, mode: SourceMode) -> (Value, Vec<f64>, f64) {
    let t0 = Instant::now();
    let hs = HoleSpace::new(k);
    let n_t = hs.tuples.len();
    let n_states = n_t * N_MASK;

    let piece_moves: [MoveSet; 7] = std::array::from_fn(MoveSet::for_piece);
    let union_ms = MoveSet::union_non_o();

    let mut v = vec![0.0f64; n_states];
    let mut tv = vec![0.0f64; n_states];
    let mut ev_dig = vec![0.0f64; n_states];
    let mut span = f64::INFINITY;
    let mut eta = 0.0f64;
    let mut iters = 0usize;
    let damp = 0.9f64; // ensures aperiodic stability while staying very fast
    let tol = 1e-9f64;
    let max_iters = 600usize;

    for it in 1..=max_iters {
        iters = it;
        // Precompute EV_dig[hi, s'] = E_{h_new | h_last}[V(next(hi, h_new), s')]
        for hi in 0..n_t {
            let trans = &hs.next[hi];
            let base = hi * N_MASK;
            let dst = &mut ev_dig[base..base + N_MASK];
            for s in 0..N_MASK {
                let mut acc = 0.0;
                for &(nhi, prob) in trans {
                    acc += prob * v[nhi * N_MASK + s];
                }
                dst[s] = acc;
            }
        }

        let mut min_d = f64::INFINITY;
        let mut max_d = f64::NEG_INFINITY;
        for hi in 0..n_t {
            let h0 = hs.tuples[hi][0];
            let base = hi * N_MASK;
            let ev_n = &v[base..base + N_MASK];
            let ev_d = &ev_dig[base..base + N_MASK];
            for s in 0..N_MASK {
                let val = match mode {
                    SourceMode::FreeNonO => best_action(&union_ms, h0, s, ev_n, ev_d).0,
                    SourceMode::Iid7 => {
                        let mut sum = 0.0;
                        for p in 0..7 {
                            sum += best_action(&piece_moves[p], h0, s, ev_n, ev_d).0;
                        }
                        sum / 7.0
                    }
                };
                tv[base + s] = val;
                let diff = val - ev_n[s];
                if diff < min_d {
                    min_d = diff;
                }
                if diff > max_d {
                    max_d = diff;
                }
            }
        }
        span = max_d - min_d;
        eta = 0.5 * (min_d + max_d);
        let ref_val = tv[0];
        for i in 0..n_states {
            let upd = tv[i] - ref_val;
            v[i] = (1.0 - damp) * v[i] + damp * upd;
        }
        if span < tol {
            break;
        }
    }

    // Extract greedy optimal policy & run stationary distribution power iteration
    let n_pol = match mode {
        SourceMode::FreeNonO => 1usize,
        SourceMode::Iid7 => 7usize,
    };
    let mut pol = vec![Action { is_dig: false, ns: 0 }; n_states * n_pol];
    // Recompute EV_dig once from converged v
    for hi in 0..n_t {
        let trans = &hs.next[hi];
        let base = hi * N_MASK;
        for s in 0..N_MASK {
            let mut acc = 0.0;
            for &(nhi, prob) in trans {
                acc += prob * v[nhi * N_MASK + s];
            }
            ev_dig[base + s] = acc;
        }
    }
    for hi in 0..n_t {
        let h0 = hs.tuples[hi][0];
        let base = hi * N_MASK;
        let ev_n = &v[base..base + N_MASK];
        let ev_d = &ev_dig[base..base + N_MASK];
        for s in 0..N_MASK {
            match mode {
                SourceMode::FreeNonO => {
                    pol[base + s] = best_action(&union_ms, h0, s, ev_n, ev_d).1;
                }
                SourceMode::Iid7 => {
                    for p in 0..7 {
                        pol[(base + s) * 7 + p] =
                            best_action(&piece_moves[p], h0, s, ev_n, ev_d).1;
                    }
                }
            }
        }
    }

    let mut mu = vec![1.0 / (n_states as f64); n_states];
    let mut mu_nxt = vec![0.0f64; n_states];
    let mut mu_diff = 1.0f64;
    let pw = 1.0 / (n_pol as f64);
    for _ in 0..2000 {
        mu_nxt.fill(0.0);
        for hi in 0..n_t {
            let base = hi * N_MASK;
            let trans = &hs.next[hi];
            for s in 0..N_MASK {
                let m = mu[base + s];
                if m == 0.0 {
                    continue;
                }
                let w = m * pw;
                for pi in 0..n_pol {
                    let a = pol[(base + s) * n_pol + pi];
                    if a.is_dig {
                        for &(nhi, prob) in trans {
                            mu_nxt[nhi * N_MASK + a.ns] += w * prob;
                        }
                    } else {
                        mu_nxt[base + a.ns] += w;
                    }
                }
            }
        }
        mu_diff = 0.0;
        for i in 0..n_states {
            mu_diff += (mu_nxt[i] - mu[i]).abs();
        }
        std::mem::swap(&mut mu, &mut mu_nxt);
        if mu_diff < 1e-12 {
            break;
        }
    }

    // Collect stationary metrics
    let mut dig_mass = 0.0f64;
    let mut sealed_mass = 0.0f64;
    let mut l1_dig_sum = 0.0f64;
    let mut l1_sealed_sum = 0.0f64;
    let mut vfit_denom = 0.0f64;
    let mut vfit_skip = 0.0f64;
    let mut pred_seal = [0.0f64; 3];
    let mut obs_seal = [0.0f64; 3];
    let mut seal_denom = [0.0f64; 3];

    for hi in 0..n_t {
        let tup = hs.tuples[hi];
        let h0 = tup[0];
        let base = hi * N_MASK;
        for s in 0..N_MASK {
            let m = mu[base + s];
            if m == 0.0 {
                continue;
            }
            let pop = s.count_ones() as f64;
            let is_sealed = ((s >> h0) & 1) != 0;
            if is_sealed {
                sealed_mass += m;
                l1_sealed_sum += m * pop;
            }
            let w = m * pw;
            for pi in 0..n_pol {
                let a = pol[(base + s) * n_pol + pi];
                let can_dig = !is_sealed
                    && match mode {
                        SourceMode::FreeNonO => union_ms.dig[h0].iter().any(|&seg| (s as u16 & seg) == 0),
                        SourceMode::Iid7 => piece_moves[pi].dig[h0].iter().any(|&seg| (s as u16 & seg) == 0),
                    };
                if can_dig {
                    vfit_denom += w;
                    if !a.is_dig {
                        vfit_skip += w;
                    }
                }
                if a.is_dig {
                    dig_mass += w;
                    l1_dig_sum += w * pop;
                    let sp = a.ns;
                    for step in 1..=k {
                        seal_denom[step - 1] += w;
                        let mut p_blind = 0.0;
                        for c in 0..10 {
                            if ((sp >> c) & 1) != 0 {
                                p_blind += hs.k_pow[step - 1][h0][c];
                            }
                        }
                        pred_seal[step - 1] += w * p_blind;
                        if step < k {
                            let h_tgt = tup[step];
                            if ((sp >> h_tgt) & 1) != 0 {
                                obs_seal[step - 1] += w;
                            }
                        } else {
                            // step == k: average over h_new ~ K(h_{k-1}, .)
                            let last = tup[k - 1];
                            let mut o_p = 0.0;
                            for hn in 0..10 {
                                if ((sp >> hn) & 1) != 0 {
                                    o_p += k_prob(last, hn);
                                }
                            }
                            obs_seal[step - 1] += w * o_p;
                        }
                    }
                }
            }
        }
    }

    let elapsed_s = t0.elapsed().as_secs_f64();
    let mode_name = match mode {
        SourceMode::FreeNonO => "free_non_o",
        SourceMode::Iid7 => "iid_7",
    };
    let mut r_map = serde_json::Map::new();
    for step in 1..=k {
        let pr = pred_seal[step - 1] / seal_denom[step - 1];
        let ob = obs_seal[step - 1] / seal_denom[step - 1];
        r_map.insert(
            step.to_string(),
            json!({
                "pred_rate": (pr * 100000.0).round() / 100000.0,
                "obs_rate": (ob * 100000.0).round() / 100000.0,
                "R": if pr > 0.0 { (ob / pr * 10000.0).round() / 10000.0 } else { 0.0 },
            }),
        );
    }

    let res = json!({
        "k": k,
        "source": mode_name,
        "states": n_states,
        "iters": iters,
        "rvi_span": span,
        "mu_l1_residual": mu_diff,
        "eta_star_digs_per_lock": eta,
        "stationary_dig_rate": dig_mass,
        "rho_star_locks_per_dig": 1.0 / eta,
        "expected_locks_100L": 100.0 / eta,
        "sealed_state_mass": sealed_mass,
        "mean_l1_before_dig": l1_dig_sum / dig_mass,
        "mean_l1_before_sealed": if sealed_mass > 0.0 { l1_sealed_sum / sealed_mass } else { 0.0 },
        "vfit_skip_rate_given_can_dig": if vfit_denom > 0.0 { vfit_skip / vfit_denom } else { 0.0 },
        "seal_R": r_map,
        "elapsed_s": (elapsed_s * 1000.0).round() / 1000.0,
    });
    println!(
        "{mode_name:10} k={k} states={n_states:6} it={iters:3} span={span:.2e} rho*={:.5} (100L={:.2}) L1_dig={:.3} V_skip={:.4} R1={:.4} t={:.2}s",
        1.0 / eta,
        100.0 / eta,
        l1_dig_sum / dig_mass,
        if vfit_denom > 0.0 { vfit_skip / vfit_denom } else { 0.0 },
        obs_seal[0] / pred_seal[0],
        elapsed_s
    );
    (res, v, eta)
}

fn main() {
    let args: Vec<String> = env::args().collect();
    let mut out_path = String::from("research/math_structure/phase2/data/duality_mdp.json");
    let mut i = 1;
    while i < args.len() {
        if args[i] == "--out" {
            i += 1;
            out_path = args[i].clone();
        }
        i += 1;
    }

    let mut runs = Vec::new();
    for mode in [SourceMode::FreeNonO, SourceMode::Iid7] {
        for k in [1usize, 2, 3] {
            let (res, _, _) = solve(k, mode);
            assert!(res["rvi_span"].as_f64().unwrap() < 1e-8, "RVI failed to converge");
            let eta = res["eta_star_digs_per_lock"].as_f64().unwrap();
            let sd = res["stationary_dig_rate"].as_f64().unwrap();
            assert!((eta - sd).abs() < 1e-6, "eta vs stationary dig rate mismatch: {eta} vs {sd}");
            runs.push(res);
        }
    }

    let out = json!({
        "model": "Clean-Reset single-layer L1 average-cost MDP (idealized, NOT a lower bound on full game)",
        "hole_kernel": "JstrisRounded (reject duplicate)",
        "runs": runs,
    });
    let mut f = File::create(&out_path).expect("create json");
    writeln!(f, "{}", serde_json::to_string_pretty(&out).unwrap()).unwrap();
}

#[cfg(test)]
mod tests {
    use super::*;

    fn mirror_mask(s: usize) -> usize {
        let mut out = 0usize;
        for c in 0..10 {
            if ((s >> c) & 1) != 0 {
                out |= 1 << (9 - c);
            }
        }
        out
    }

    #[test]
    fn test_k1_convergence_and_mirror_symmetry() {
        for mode in [SourceMode::FreeNonO, SourceMode::Iid7] {
            let (res, v, eta) = solve(1, mode);
            assert!(res["rvi_span"].as_f64().unwrap() < 1e-8);
            let sd = res["stationary_dig_rate"].as_f64().unwrap();
            assert!((eta - sd).abs() < 1e-6);
            // Mirror symmetry: V(h, s) == V(9-h, mirror(s))
            let mut max_asym = 0.0f64;
            for h in 0..10 {
                for s in 0..N_MASK {
                    let diff = (v[h * N_MASK + s] - v[(9 - h) * N_MASK + mirror_mask(s)]).abs();
                    if diff > max_asym {
                        max_asym = diff;
                    }
                }
            }
            assert!(max_asym < 1e-7, "mirror asymmetry too large: {max_asym}");
        }
    }
}
