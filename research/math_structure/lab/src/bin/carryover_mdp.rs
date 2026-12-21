//! Research 3B:
//!   Axis 1: Carryover-Reset single-layer L1 average-cost MDP across m in {0..=5}, k in {1, 2},
//!           piece sources {free_non_o, iid_7}, and reset modes:
//!             - blind_m  : L1 clear resets to uniform random subset R of size m in 0..=1022
//!             - sculpt_m : L1 clear resets to uniform random subset R of size m avoiding current hole h
//!   Axis 2: Exact k=4 Clean-Reset (m=0) for free_non_o (7,457,670 states), parallelized with
//!           std::thread::scope across 4 threads to verify geometric decay of lookahead value.
//!
//! NOTE: Neither blind_m nor sculpt_m is a proven lower bound on the full game; they are exact
//! idealized duality benchmarks quantifying carryover mass & sculpting marginal value.

use serde_json::{json, Value};
use std::collections::HashMap;
use std::env;
use std::fs::File;
use std::io::Write;
use std::thread;
use std::time::Instant;

const FULL: usize = 0x3FF;
const N_MASK: usize = 1023;
const NUM_THREADS: usize = 4;

const Q_W: [f64; 10] = [
    1.0 / 18.0, 1.0 / 9.0, 1.0 / 9.0, 1.0 / 9.0, 1.0 / 9.0,
    1.0 / 9.0, 1.0 / 9.0, 1.0 / 9.0, 1.0 / 9.0, 1.0 / 18.0,
];

#[inline]
fn k_prob(h: usize, c: usize) -> f64 {
    if c == h { 0.0 } else { Q_W[c] / (1.0 - Q_W[h]) }
}

fn bottom_widths(p: usize) -> &'static [usize] {
    match p {
        0 => &[1, 4], 1 => &[2], 2 => &[1, 3], 3 => &[1, 2],
        4 => &[1, 2], 5 => &[1, 2, 3], 6 => &[1, 2, 3], _ => unreachable!(),
    }
}

fn dig_segments(p: usize) -> &'static [(i32, i32)] {
    match p {
        0 => &[(0, 0)], 1 => &[], 2 => &[(-1, 0), (-1, 1), (0, 1)],
        3 => &[(-1, 0)], 4 => &[(0, 1)], 5 => &[(-2, 0), (0, 0)],
        6 => &[(0, 0), (0, 2)], _ => unreachable!(),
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
                    v.push((((1u16 << w) - 1) << (c_lo as u32)) as u16);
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
            for h in 0..10 { dig[h].extend(&m.dig[h]); }
        }
        low.sort_unstable(); low.dedup();
        for h in 0..10 { dig[h].sort_unstable(); dig[h].dedup(); }
        Self { low, dig }
    }
}

struct HoleSpace {
    k: usize,
    tuples: Vec<[usize; 4]>,
    next: Vec<[(usize, f64); 9]>,
    k_pow: Vec<[[f64; 10]; 10]>,
}

impl HoleSpace {
    fn new(k: usize) -> Self {
        assert!((1..=4).contains(&k));
        let mut tuples = Vec::new();
        let mut cur = [0usize; 4];
        fn rec(k: usize, depth: usize, cur: &mut [usize; 4], out: &mut Vec<[usize; 4]>) {
            if depth == k { out.push(*cur); return; }
            for h in 0..10 {
                if depth > 0 && h == cur[depth - 1] { continue; }
                cur[depth] = h;
                rec(k, depth + 1, cur, out);
            }
        }
        rec(k, 0, &mut cur, &mut tuples);
        let n_t = tuples.len();
        let mut lookup = HashMap::with_capacity(n_t * 2);
        for (i, &t) in tuples.iter().enumerate() { lookup.insert(t, i); }
        let mut next = vec![[(0usize, 0.0f64); 9]; n_t];
        for (i, &t) in tuples.iter().enumerate() {
            let last = t[k - 1];
            let mut idx = 0;
            for hn in 0..10 {
                if hn == last { continue; }
                let mut nt = [0usize; 4];
                for j in 0..(k - 1) { nt[j] = t[j + 1]; }
                nt[k - 1] = hn;
                next[i][idx] = (lookup[&nt], k_prob(last, hn));
                idx += 1;
            }
        }
        let mut k1 = [[0.0f64; 10]; 10];
        for i in 0..10 { for j in 0..10 { k1[i][j] = k_prob(i, j); } }
        let mut k_pow = vec![k1];
        for m in 1..4 {
            let prev = k_pow[m - 1];
            let mut c = [[0.0f64; 10]; 10];
            for i in 0..10 { for mid in 0..10 { for j in 0..10 { c[i][j] += prev[i][mid] * k1[mid][j]; } } }
            k_pow.push(c);
        }
        Self { k, tuples, next, k_pow }
    }
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum SourceMode { FreeNonO, Iid7 }

#[derive(Clone, Copy, PartialEq, Eq)]
enum ResetMode { Blind, Sculpt }

struct ResetTable {
    all_m: Vec<usize>,
    avoid_h_m: [Vec<usize>; 10],
}

impl ResetTable {
    fn new(m: usize) -> Self {
        let mut all_m = Vec::new();
        let mut avoid_h_m: [Vec<usize>; 10] = Default::default();
        for s in 0..N_MASK {
            if s.count_ones() as usize == m {
                all_m.push(s);
                for h in 0..10 {
                    if ((s >> h) & 1) == 0 { avoid_h_m[h].push(s); }
                }
            }
        }
        Self { all_m, avoid_h_m }
    }
}

/// For clear action, ns == FULL is a sentinel meaning reset distribution.
#[inline]
fn best_action(
    ms: &MoveSet,
    h0: usize,
    s: usize,
    ev_nodig: &[f64],
    ev_dig: &[f64],
    ev_nodig_reset: f64,
    ev_dig_reset: f64,
) -> (f64, bool, usize) {
    let mut best_v = ev_nodig[s];
    let mut best_dig = false;
    let mut best_ns = s;
    let su = s as u16;
    for &seg in &ms.low {
        if (su & seg) == 0 {
            let ns = s | (seg as usize);
            let val = if ns == FULL { ev_nodig_reset } else { ev_nodig[ns] };
            if val > best_v { best_v = val; best_dig = false; best_ns = ns; }
        }
    }
    if (su & (1u16 << h0)) == 0 {
        for &seg in &ms.dig[h0] {
            if (su & seg) == 0 {
                let ns = s | (seg as usize);
                let val = 1.0 + if ns == FULL { ev_dig_reset } else { ev_dig[ns] };
                if val > best_v { best_v = val; best_dig = true; best_ns = ns; }
            }
        }
    }
    (best_v, best_dig, best_ns)
}

fn solve_carryover(k: usize, m: usize, mode: SourceMode, rmode: ResetMode, tol: f64, threads: usize) -> (Value, f64) {
    let t0 = Instant::now();
    let hs = HoleSpace::new(k);
    let n_t = hs.tuples.len();
    let n_states = n_t * N_MASK;
    let rt = ResetTable::new(m);
    let piece_moves: [MoveSet; 7] = std::array::from_fn(MoveSet::for_piece);
    let union_ms = MoveSet::union_non_o();

    let mut v = vec![0.0f64; n_states];
    let mut tv = vec![0.0f64; n_states];
    let mut ev_dig = vec![0.0f64; n_states];
    let mut ev_n_reset = vec![0.0f64; n_t];
    let mut ev_d_reset = vec![0.0f64; n_t];

    let damp = 0.9f64;
    let mut span = f64::INFINITY;
    let mut eta = 0.0f64;
    let mut iters = 0usize;
    let max_iters = 600usize;
    let chunk_t = (n_t + threads - 1) / threads;

    for it in 1..=max_iters {
        iters = it;
        // 1) Precompute ev_dig, ev_n_reset, ev_d_reset in parallel over hole tuples
        {
            let v_ref = &v;
            let hs_ref = &hs;
            let rt_ref = &rt;
            let ev_d_chunks = ev_dig.chunks_mut(chunk_t * N_MASK);
            let enr_chunks = ev_n_reset.chunks_mut(chunk_t);
            let edr_chunks = ev_d_reset.chunks_mut(chunk_t);
            thread::scope(|sc| {
                for (ci, ((ed_c, enr_c), edr_c)) in ev_d_chunks.zip(enr_chunks).zip(edr_chunks).enumerate() {
                    let t_start = ci * chunk_t;
                    sc.spawn(move || {
                        for local in 0..enr_c.len() {
                            let hi = t_start + local;
                            let trans = &hs_ref.next[hi];
                            let dst = &mut ed_c[local * N_MASK..(local + 1) * N_MASK];
                            for s in 0..N_MASK {
                                let mut acc = 0.0;
                                for &(nhi, prob) in trans {
                                    acc += prob * v_ref[nhi * N_MASK + s];
                                }
                                dst[s] = acc;
                            }
                            let tup = hs_ref.tuples[hi];
                            let h0 = tup[0];
                            // Non-dig reset keeps hi unchanged (hole h0 unchanged!)
                            let n_list = match rmode {
                                ResetMode::Blind => &rt_ref.all_m,
                                ResetMode::Sculpt => &rt_ref.avoid_h_m[h0],
                            };
                            let mut n_sum = 0.0;
                            let v_hi = &v_ref[hi * N_MASK..(hi + 1) * N_MASK];
                            for &r in n_list { n_sum += v_hi[r]; }
                            enr_c[local] = n_sum / (n_list.len() as f64);

                            // Dig reset transitions to next hole tuple!
                            let mut d_acc = 0.0;
                            for &(nhi, prob) in trans {
                                let nh0 = hs_ref.tuples[nhi][0];
                                let d_list = match rmode {
                                    ResetMode::Blind => &rt_ref.all_m,
                                    ResetMode::Sculpt => &rt_ref.avoid_h_m[nh0],
                                };
                                let v_nhi = &v_ref[nhi * N_MASK..(nhi + 1) * N_MASK];
                                let mut s_sum = 0.0;
                                for &r in d_list { s_sum += v_nhi[r]; }
                                d_acc += prob * (s_sum / (d_list.len() as f64));
                            }
                            edr_c[local] = d_acc;
                        }
                    });
                }
            });
        }

        // 2) Bellman backup in parallel
        let mut bounds = vec![(f64::INFINITY, f64::NEG_INFINITY); threads];
        {
            let v_ref = &v;
            let ed_ref = &ev_dig;
            let enr_ref = &ev_n_reset;
            let edr_ref = &ev_d_reset;
            let hs_ref = &hs;
            let pm_ref = &piece_moves;
            let um_ref = &union_ms;
            let tv_chunks = tv.chunks_mut(chunk_t * N_MASK);
            thread::scope(|sc| {
                for (ci, (tv_c, b_slot)) in tv_chunks.zip(bounds.iter_mut()).enumerate() {
                    let t_start = ci * chunk_t;
                    sc.spawn(move || {
                        let mut mn = f64::INFINITY;
                        let mut mx = f64::NEG_INFINITY;
                        let len_t = tv_c.len() / N_MASK;
                        for local in 0..len_t {
                            let hi = t_start + local;
                            let h0 = hs_ref.tuples[hi][0];
                            let base = hi * N_MASK;
                            let ev_n = &v_ref[base..base + N_MASK];
                            let ev_d = &ed_ref[base..base + N_MASK];
                            let enr = enr_ref[hi];
                            let edr = edr_ref[hi];
                            let dst = &mut tv_c[local * N_MASK..(local + 1) * N_MASK];
                            for s in 0..N_MASK {
                                let val = match mode {
                                    SourceMode::FreeNonO => best_action(um_ref, h0, s, ev_n, ev_d, enr, edr).0,
                                    SourceMode::Iid7 => {
                                        let mut sum = 0.0;
                                        for p in 0..7 {
                                            sum += best_action(&pm_ref[p], h0, s, ev_n, ev_d, enr, edr).0;
                                        }
                                        sum / 7.0
                                    }
                                };
                                dst[s] = val;
                                let diff = val - ev_n[s];
                                if diff < mn { mn = diff; }
                                if diff > mx { mx = diff; }
                            }
                        }
                        *b_slot = (mn, mx);
                    });
                }
            });
        }

        let min_d = bounds.iter().map(|x| x.0).fold(f64::INFINITY, f64::min);
        let max_d = bounds.iter().map(|x| x.1).fold(f64::NEG_INFINITY, f64::max);
        span = max_d - min_d;
        eta = 0.5 * (min_d + max_d);
        let ref_val = tv[0];
        thread::scope(|sc| {
            let vc = v.chunks_mut(chunk_t * N_MASK);
            let tc = tv.chunks(chunk_t * N_MASK);
            for (v_c, t_c) in vc.zip(tc) {
                sc.spawn(move || {
                    for i in 0..v_c.len() {
                        v_c[i] = (1.0 - damp) * v_c[i] + damp * (t_c[i] - ref_val);
                    }
                });
            }
        });
        if span < tol { break; }
    }

    // Recompute ev_dig and reset tables from converged v, then compute stationary metrics
    // (For k=4 we still compute stationary metrics accurately via power iteration on the compact policy!)
    for hi in 0..n_t {
        let trans = &hs.next[hi];
        let base = hi * N_MASK;
        for s in 0..N_MASK {
            let mut acc = 0.0;
            for &(nhi, prob) in trans { acc += prob * v[nhi * N_MASK + s]; }
            ev_dig[base + s] = acc;
        }
        let h0 = hs.tuples[hi][0];
        let n_list = match rmode { ResetMode::Blind => &rt.all_m, ResetMode::Sculpt => &rt.avoid_h_m[h0] };
        let v_hi = &v[base..base + N_MASK];
        ev_n_reset[hi] = n_list.iter().map(|&r| v_hi[r]).sum::<f64>() / (n_list.len() as f64);
        let mut d_acc = 0.0;
        for &(nhi, prob) in trans {
            let nh0 = hs.tuples[nhi][0];
            let d_list = match rmode { ResetMode::Blind => &rt.all_m, ResetMode::Sculpt => &rt.avoid_h_m[nh0] };
            let v_nhi = &v[nhi * N_MASK..(nhi + 1) * N_MASK];
            d_acc += prob * (d_list.iter().map(|&r| v_nhi[r]).sum::<f64>() / (d_list.len() as f64));
        }
        ev_d_reset[hi] = d_acc;
    }

    let n_pol = match mode { SourceMode::FreeNonO => 1usize, SourceMode::Iid7 => 7usize };
    // Store policy compactly as u16: bit 15 = is_dig, low 11 bits = ns (0..1023, 1023 = FULL/reset)
    let mut pol = vec![0u16; n_states * n_pol];
    for hi in 0..n_t {
        let h0 = hs.tuples[hi][0];
        let base = hi * N_MASK;
        let ev_n = &v[base..base + N_MASK];
        let ev_d = &ev_dig[base..base + N_MASK];
        let enr = ev_n_reset[hi];
        let edr = ev_d_reset[hi];
        for s in 0..N_MASK {
            match mode {
                SourceMode::FreeNonO => {
                    let (_, dg, ns) = best_action(&union_ms, h0, s, ev_n, ev_d, enr, edr);
                    pol[base + s] = ((dg as u16) << 15) | (ns as u16);
                }
                SourceMode::Iid7 => {
                    for p in 0..7 {
                        let (_, dg, ns) = best_action(&piece_moves[p], h0, s, ev_n, ev_d, enr, edr);
                        pol[(base + s) * 7 + p] = ((dg as u16) << 15) | (ns as u16);
                    }
                }
            }
        }
    }

    let mut mu = vec![1.0 / (n_states as f64); n_states];
    let mut mu_nxt = vec![0.0f64; n_states];
    let mut mu_diff = 1.0f64;
    let pw = 1.0 / (n_pol as f64);
    for _ in 0..1500 {
        mu_nxt.fill(0.0);
        for hi in 0..n_t {
            let base = hi * N_MASK;
            let trans = &hs.next[hi];
            let h0 = hs.tuples[hi][0];
            for s in 0..N_MASK {
                let mm = mu[base + s];
                if mm == 0.0 { continue; }
                let w = mm * pw;
                for pi in 0..n_pol {
                    let code = pol[(base + s) * n_pol + pi];
                    let is_dig = (code >> 15) != 0;
                    let ns = (code & 0x7FF) as usize;
                    if is_dig {
                        if ns == FULL {
                            for &(nhi, prob) in trans {
                                let nh0 = hs.tuples[nhi][0];
                                let d_list = match rmode { ResetMode::Blind => &rt.all_m, ResetMode::Sculpt => &rt.avoid_h_m[nh0] };
                                let rw = w * prob / (d_list.len() as f64);
                                let nb = nhi * N_MASK;
                                for &r in d_list { mu_nxt[nb + r] += rw; }
                            }
                        } else {
                            for &(nhi, prob) in trans { mu_nxt[nhi * N_MASK + ns] += w * prob; }
                        }
                    } else if ns == FULL {
                        let n_list = match rmode { ResetMode::Blind => &rt.all_m, ResetMode::Sculpt => &rt.avoid_h_m[h0] };
                        let rw = w / (n_list.len() as f64);
                        for &r in n_list { mu_nxt[base + r] += rw; }
                    } else {
                        mu_nxt[base + ns] += w;
                    }
                }
            }
        }
        mu_diff = 0.0;
        for i in 0..n_states { mu_diff += (mu_nxt[i] - mu[i]).abs(); }
        std::mem::swap(&mut mu, &mut mu_nxt);
        if mu_diff < 1e-11 { break; }
    }

    let mut dig_mass = 0.0f64;
    let mut sealed_mass = 0.0f64;
    let mut l1_dig_sum = 0.0f64;
    let mut l1_sealed_sum = 0.0f64;
    let mut vfit_denom = 0.0f64;
    let mut vfit_skip = 0.0f64;
    let mut pred_seal = [0.0f64; 4];
    let mut obs_seal = [0.0f64; 4];
    let mut seal_denom = [0.0f64; 4];

    for hi in 0..n_t {
        let tup = hs.tuples[hi];
        let h0 = tup[0];
        let base = hi * N_MASK;
        let trans = &hs.next[hi];
        for s in 0..N_MASK {
            let mm = mu[base + s];
            if mm == 0.0 { continue; }
            let pop = s.count_ones() as f64;
            let is_sealed = ((s >> h0) & 1) != 0;
            if is_sealed { sealed_mass += mm; l1_sealed_sum += mm * pop; }
            let w = mm * pw;
            for pi in 0..n_pol {
                let code = pol[(base + s) * n_pol + pi];
                let is_dig = (code >> 15) != 0;
                let ns = (code & 0x7FF) as usize;
                let can_dig = !is_sealed && match mode {
                    SourceMode::FreeNonO => union_ms.dig[h0].iter().any(|&seg| (s as u16 & seg) == 0),
                    SourceMode::Iid7 => piece_moves[pi].dig[h0].iter().any(|&seg| (s as u16 & seg) == 0),
                };
                if can_dig { vfit_denom += w; if !is_dig { vfit_skip += w; } }
                if is_dig {
                    dig_mass += w;
                    l1_dig_sum += w * pop;
                    if ns == FULL {
                        // Average over reset subsets
                        for step in 1..=k {
                            seal_denom[step - 1] += w;
                            pred_seal[step - 1] += w * (m as f64 / 10.0); // uniform subset mean over K^step!
                            if step == 1 && rmode == ResetMode::Sculpt {
                                obs_seal[0] += 0.0; // sculpt explicitly avoids h1
                            } else {
                                // Exact average over (nhi, prob, r)
                                let mut o_p = 0.0;
                                if step < k {
                                    let h_tgt = tup[step];
                                    for &(nhi, prob) in trans {
                                        let nh0 = hs.tuples[nhi][0];
                                        let d_list = match rmode { ResetMode::Blind => &rt.all_m, ResetMode::Sculpt => &rt.avoid_h_m[nh0] };
                                        let frac = d_list.iter().filter(|&&r| ((r >> h_tgt) & 1) != 0).count() as f64 / (d_list.len() as f64);
                                        o_p += prob * frac;
                                    }
                                } else {
                                    for &(nhi, prob) in trans {
                                        let nh0 = hs.tuples[nhi][0];
                                        let d_list = match rmode { ResetMode::Blind => &rt.all_m, ResetMode::Sculpt => &rt.avoid_h_m[nh0] };
                                        let last = hs.tuples[nhi][k - 1];
                                        let mut inner = 0.0;
                                        for hn in 0..10 {
                                            if hn == last { continue; }
                                            let kp = k_prob(last, hn);
                                            let frac = if rmode == ResetMode::Sculpt && k == 1 && hn == nh0 { 0.0 } else {
                                                d_list.iter().filter(|&&r| ((r >> hn) & 1) != 0).count() as f64 / (d_list.len() as f64)
                                            };
                                            inner += kp * frac;
                                        }
                                        o_p += prob * inner;
                                    }
                                }
                                obs_seal[step - 1] += w * o_p;
                            }
                        }
                    } else {
                        for step in 1..=k {
                            seal_denom[step - 1] += w;
                            let mut p_b = 0.0;
                            for c in 0..10 { if ((ns >> c) & 1) != 0 { p_b += hs.k_pow[step - 1][h0][c]; } }
                            pred_seal[step - 1] += w * p_b;
                            if step < k {
                                if ((ns >> tup[step]) & 1) != 0 { obs_seal[step - 1] += w; }
                            } else {
                                let last = tup[k - 1];
                                let mut o_p = 0.0;
                                for hn in 0..10 { if ((ns >> hn) & 1) != 0 { o_p += k_prob(last, hn); } }
                                obs_seal[step - 1] += w * o_p;
                            }
                        }
                    }
                }
            }
        }
    }

    let elapsed_s = t0.elapsed().as_secs_f64();
    let mode_s = match mode { SourceMode::FreeNonO => "free_non_o", SourceMode::Iid7 => "iid_7" };
    let rmode_s = match rmode { ResetMode::Blind => "blind", ResetMode::Sculpt => "sculpt" };
    let mut r_map = serde_json::Map::new();
    for step in 1..=k {
        let pr = pred_seal[step - 1] / seal_denom[step - 1];
        let ob = obs_seal[step - 1] / seal_denom[step - 1];
        r_map.insert(step.to_string(), json!({
            "pred_rate": (pr * 100000.0).round() / 100000.0,
            "obs_rate": (ob * 100000.0).round() / 100000.0,
            "R": if pr > 0.0 { (ob / pr * 10000.0).round() / 10000.0 } else { 0.0 },
        }));
    }
    let res = json!({
        "source": mode_s,
        "reset": rmode_s,
        "m": m,
        "k": k,
        "states": n_states,
        "iters": iters,
        "rvi_span": span,
        "mu_l1_residual": mu_diff,
        "eta_star": eta,
        "stationary_dig_rate": dig_mass,
        "rho_star": 1.0 / eta,
        "expected_locks_100L": 100.0 / eta,
        "sealed_state_mass": sealed_mass,
        "mean_l1_before_dig": l1_dig_sum / dig_mass,
        "mean_l1_before_sealed": if sealed_mass > 0.0 { l1_sealed_sum / sealed_mass } else { 0.0 },
        "vfit_skip_rate": if vfit_denom > 0.0 { vfit_skip / vfit_denom } else { 0.0 },
        "seal_R": r_map,
        "elapsed_s": (elapsed_s * 1000.0).round() / 1000.0,
    });
    println!(
        "{mode_s:10} {rmode_s:6} m={m} k={k} it={iters:3} span={span:.2e} rho*={:.5} (100L={:.2}) L1_dig={:.3} V_skip={:.4} seal={:.3} R1={:.4} t={:.2}s",
        1.0 / eta, 100.0 / eta, l1_dig_sum / dig_mass,
        if vfit_denom > 0.0 { vfit_skip / vfit_denom } else { 0.0 },
        sealed_mass, obs_seal[0] / pred_seal[0], elapsed_s
    );
    (res, eta)
}

fn main() {
    let args: Vec<String> = env::args().collect();
    let mut out_path = String::from("research/math_structure/phase3/data/carryover_mdp.json");
    let mut i = 1;
    while i < args.len() {
        if args[i] == "--out" { i += 1; out_path = args[i].clone(); }
        i += 1;
    }

    let mut axis1 = Vec::new();
    for mode in [SourceMode::FreeNonO, SourceMode::Iid7] {
        for k in [1usize, 2] {
            for m in 0..=5 {
                let rmodes = if m == 0 { vec![ResetMode::Blind] } else { vec![ResetMode::Blind, ResetMode::Sculpt] };
                for rmode in rmodes {
                    let (res, eta) = solve_carryover(k, m, mode, rmode, 1e-9, NUM_THREADS);
                    assert!(res["rvi_span"].as_f64().unwrap() < 1e-8);
                    let sd = res["stationary_dig_rate"].as_f64().unwrap();
                    assert!((eta - sd).abs() < 1e-6, "eta mismatch: {eta} vs {sd}");
                    axis1.push(res);
                }
            }
        }
    }

    // Axis 2: Exact k=4 Clean-Reset (m=0) for free_non_o
    println!("--- Axis 2: exact k=4 (7,457,670 states, 4 threads) ---");
    let (k4_res, k4_eta) = solve_carryover(4, 0, SourceMode::FreeNonO, ResetMode::Blind, 1e-8, NUM_THREADS);
    assert!(k4_res["rvi_span"].as_f64().unwrap() < 1e-7);
    let k4_sd = k4_res["stationary_dig_rate"].as_f64().unwrap();
    assert!((k4_eta - k4_sd).abs() < 1e-5, "k4 eta mismatch: {k4_eta} vs {k4_sd}");

    let out = json!({
        "model": "Carryover-Reset single-layer L1 average-cost MDP (idealized, NOT a lower bound on full game)",
        "axis1_carryover_sweep": axis1,
        "axis2_free_non_o_k4": k4_res,
    });
    let mut f = File::create(&out_path).expect("create json");
    writeln!(f, "{}", serde_json::to_string_pretty(&out).unwrap()).unwrap();
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_m0_matches_phase2_and_parallel_eq_serial() {
        let (r1, e1) = solve_carryover(1, 0, SourceMode::FreeNonO, ResetMode::Blind, 1e-9, 1);
        let (r4, e4) = solve_carryover(1, 0, SourceMode::FreeNonO, ResetMode::Blind, 1e-9, 4);
        assert!((e1 - e4).abs() < 1e-8);
        // Phase 2 duality_mdp.rs: free_non_o k=1 eta_star = 0.7178429197637854
        let expected_eta = 0.7178429197637854;
        assert!((e1 - expected_eta).abs() < 1e-7, "got {e1} expected {expected_eta}");
        assert!(r1["rvi_span"].as_f64().unwrap() < 1e-8);
        assert!(r4["rvi_span"].as_f64().unwrap() < 1e-8);

        let (_, ei1) = solve_carryover(1, 0, SourceMode::Iid7, ResetMode::Blind, 1e-9, 1);
        let expected_iid = 0.4711990893176458;
        assert!((ei1 - expected_iid).abs() < 1e-7, "got {ei1} expected {expected_iid}");
    }
}
