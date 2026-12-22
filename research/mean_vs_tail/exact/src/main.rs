//! Exact mean/tail frontier for a full 100-line race in the Clean-Reset model of #35.
//! Idealised model: one tracked row, i.i.d. pieces, no Hold. Not a bound on the real game.
use std::thread;
const F: usize = 1023;
const M: usize = 1023;
const R: usize = 100;

struct Holes { tup: Vec<[usize; 2]>, next: Vec<Vec<(usize, f64)>>, start: Vec<f64> }
fn holes(k: usize) -> Holes {
    let q = |c: usize| if c == 0 || c == 9 { 1. / 18. } else { 1. / 9. };
    let p = |h: usize, c: usize| if h == c { 0. } else { q(c) / (1. - q(h)) };
    let mut tup = vec![];
    for a in 0..10 { if k == 1 { tup.push([a, a]) } else { for b in 0..10 { if a != b { tup.push([a, b]) } } } }
    let find = |t: [usize; 2]| tup.iter().position(|&x| x == t).unwrap();
    let next = tup.iter().map(|t| (0..10).filter(|&c| c != t[1])
        .map(|c| (find(if k == 1 { [c, c] } else { [t[1], c] }), p(t[1], c))).collect()).collect();
    let start = tup.iter().map(|t| if k == 1 { q(t[0]) } else { q(t[0]) * p(t[0], t[1]) }).collect();
    Holes { tup, next, start }
}
struct Moves { low: Vec<usize>, dig: Vec<Vec<usize>> }
fn moves() -> Vec<Moves> {
    let w: [&[usize]; 7] = [&[1, 4], &[2], &[1, 3], &[1, 2], &[1, 2], &[1, 2, 3], &[1, 2, 3]];
    let d: [&[(i32, i32)]; 7] = [&[(0, 0)], &[], &[(-1, 0), (-1, 1), (0, 1)], &[(-1, 0)], &[(0, 1)], &[(-2, 0), (0, 0)], &[(0, 0), (0, 2)]];
    (0..7).map(|p| Moves {
        low: w[p].iter().flat_map(|&w| (0..=10 - w).map(move |c| ((1 << w) - 1) << c)).collect(),
        dig: (0..10).map(|h| d[p].iter().filter(|x| h + x.0 >= 0 && h + x.1 < 10)
            .map(|x| (x.0..=x.1).fold(0, |m, i| m | 1 << (h + i))).collect()).collect(),
    }).collect()
}
/// Per (mask, piece, top hole): the distinct successors, bit 15 marks a dig.
fn table(mv: &[Moves]) -> Vec<Vec<u16>> {
    let mut t = Vec::with_capacity(M * 70);
    for h in 0..10 { for s in 0..M { for m in mv {
        let step = |x: usize| if s | x == F { 0 } else { s | x };
        let mut v = vec![s as u16];
        for &x in &m.low { if s & x == 0 { v.push(step(x) as u16) } }
        for &x in &m.dig[h] { if s & x == 0 { v.push(step(x) as u16 | 1 << 15) } }
        v.sort(); v.dedup(); t.push(v);
    } } }
    t
}
struct Model { h: Holes, acts: Vec<Vec<u16>> }
type Policy = Vec<u16>;
impl Model {
    fn n(&self) -> usize { self.h.tup.len() * M }
    fn after(&self, v: &[f64]) -> Vec<f64> {
        let mut e = vec![0.; self.n()];
        for (i, nx) in self.h.next.iter().enumerate() { for &(j, p) in nx { for s in 0..M { e[i * M + s] += p * v[j * M + s] } } }
        e
    }
    /// One backup. nd / dg are values after a non-dig / dig. Returns values, optional argmax.
    fn backup(&self, nd: &[f64], dg: &[f64], add: f64, mul: f64, pol: Option<&mut Policy>) -> Vec<f64> {
        let mut out = vec![0.; self.n()];
        let mut keep = pol;
        for i in 0..self.h.tup.len() { let h = self.h.tup[i][0]; for s in 0..M {
            let mut sum = 0.;
            for p in 0..7 {
                let mut b = f64::NEG_INFINITY; let mut ba = 0;
                for &a in &self.acts[(h * M + s) * 7 + p] {
                    let x = i * M + (a & 1023) as usize;
                    let v = if a >> 15 == 1 { add + mul * dg[x] } else { nd[x] };
                    if v > b { b = v; ba = a }
                }
                sum += b;
                if let Some(k) = keep.as_deref_mut() { k[(i * M + s) * 7 + p] = ba }
            }
            out[i * M + s] = sum / 7.;
        } }
        out
    }
    /// beta = 0 maximises the long-run dig rate, otherwise the growth of E exp(beta D).
    fn stationary(&self, beta: f64) -> (Policy, f64) {
        let mut v = vec![if beta == 0. { 0. } else { 1. }; self.n()];
        let mut pol = vec![0; self.n() * 7];
        let mut gain = 0.;
        for it in 0..3000 {
            let e = self.after(&v);
            let mut t = if beta == 0. { self.backup(&v, &e, 1., 1., Some(&mut pol)) } else { self.backup(&v, &e, 0., beta.exp(), Some(&mut pol)) };
            let d: Vec<f64> = t.iter().zip(&v).map(|(a, b)| if beta == 0. { a - b } else { (a / b).ln() }).collect();
            let (lo, hi) = d.iter().fold((9e9f64, -9e9f64), |x, &y| (x.0.min(y), x.1.max(y)));
            gain = (lo + hi) / 2.;
            let z = t[0];
            for (a, b) in t.iter_mut().zip(&v) { *a = if beta == 0. { 0.1 * b + 0.9 * (*a - z) } else { 0.1 * b / v[0] + 0.9 * *a / z } }
            if beta == 0. { let z = t[0]; for a in &mut t { *a -= z } }
            v = t;
            if hi - lo < 1e-9 { break }
            assert!(it < 2999, "no convergence");
        }
        (pol, gain)
    }
    /// Exact CDF of the lock count for a stationary policy, by forward propagation.
    fn law(&self, pol: &Policy, max: usize) -> Vec<f64> {
        let n = self.n();
        let mut x = vec![0.; (R + 1) * n];
        for (i, p) in self.h.start.iter().enumerate() { x[R * n + i * M] = *p }
        let mut cdf = vec![0.];
        let mut done = 0.;
        for _ in 0..max {
            let chunks: Vec<(Vec<f64>, Vec<f64>)> = par(R, |r0| {
                let r = r0 + 1; let mut a = vec![0.; n]; let mut b = vec![0.; n];
                for i in 0..n { let m = x[r * n + i] / 7.; if m > 0. { let base = i / M * M; for p in 0..7 {
                    let q = pol[i * 7 + p]; let j = base + (q & 1023) as usize;
                    if q >> 15 == 1 { b[j] += m } else { a[j] += m }
                } } }
                (a, b)
            });
            let mut y = vec![0.; (R + 1) * n];
            for (r0, (a, b)) in chunks.iter().enumerate() {
                let r = r0 + 1;
                for i in 0..n { y[r * n + i] += a[i] }
                if r == 1 { done += b.iter().sum::<f64>(); continue }
                for (i, nx) in self.h.next.iter().enumerate() { for s in 0..M { let m = b[i * M + s]; if m > 0. { for &(j, p) in nx { y[(r - 1) * n + j * M + s] += m * p } } } }
            }
            x = y; cdf.push(done);
        }
        cdf
    }
    /// Best possible P(finish within b locks) over all policies, for every b.
    fn best(&self, max: usize) -> Vec<f64> {
        let n = self.n();
        let mut w: Vec<Vec<f64>> = (0..=R).map(|r| vec![if r == 0 { 1. } else { 0. }; n]).collect();
        let mut out = vec![0.];
        for b in 1..=max {
            let nx = par(R, |r0| {
                let r = r0 + 1;
                if r > b { return vec![0.; n] }
                let e = if r == 1 { w[0].clone() } else { self.after(&w[r - 1]) };
                self.backup(&w[r], &e, 0., 1., None)
            });
            for (r0, v) in nx.into_iter().enumerate() { w[r0 + 1] = v }
            out.push(self.h.start.iter().enumerate().map(|(i, p)| p * w[R][i * M]).sum());
        }
        out
    }
}
fn par<T: Send>(n: usize, f: impl Fn(usize) -> T + Sync) -> Vec<T> {
    let mut v: Vec<(usize, T)> = thread::scope(|s| {
        let hs: Vec<_> = (0..4).map(|t| { let f = &f; s.spawn(move || (t..n).step_by(4).map(|i| (i, f(i))).collect::<Vec<_>>()) }).collect();
        hs.into_iter().flat_map(|h| h.join().unwrap()).collect()
    });
    v.sort_by_key(|x| x.0); v.into_iter().map(|x| x.1).collect()
}
/// How far can a 100-line race be reduced to short windows? Costs are negated locks.
impl Model {
    /// Fewest expected locks for n more digs, then `end` as the (negated) value of the exit state.
    fn windows(&self, n: usize, end: Vec<f64>) -> Vec<(Vec<f64>, Policy)> {
        let mut out: Vec<(Vec<f64>, Policy)> = vec![(end, vec![])];
        for _ in 0..n {
            let e = self.after(&out.last().unwrap().0);
            let mut v = out.last().unwrap().0.iter().map(|x| x - 2.).collect::<Vec<_>>();
            let mut pol = vec![0; self.n() * 7];
            loop {
                let mut t = self.backup(&v, &e, 0., 1., Some(&mut pol));
                for x in &mut t { *x -= 1. }
                let d = t.iter().zip(&v).map(|(a, b)| (a - b).abs()).fold(0., f64::max);
                v = t;
                if d < 1e-11 { break }
            }
            out.push((v, pol));
        }
        out
    }
    /// Exact mean locks for R digs when the r-th remaining dig is played by pick(r).
    fn mean<'a>(&self, pick: impl Fn(usize) -> &'a Policy) -> f64 {
        let n = self.n();
        let mut w = vec![0.; n];
        for r in 1..=R {
            let (pol, e) = (pick(r), self.after(&w));
            let mut v: Vec<f64> = w.iter().map(|x| x + 2.).collect();
            loop {
                let t: Vec<f64> = (0..n).map(|i| { let base = i / M * M; 1. + (0..7).map(|p| {
                    let q = pol[i * 7 + p]; let j = base + (q & 1023) as usize;
                    if q >> 15 == 1 { e[j] } else { v[j] } }).sum::<f64>() / 7. }).collect();
                let d = t.iter().zip(&v).map(|(a, b)| (a - b).abs()).fold(0., f64::max);
                v = t;
                if d < 1e-10 { break }
            }
            w = v;
        }
        self.h.start.iter().enumerate().map(|(i, p)| p * w[i * M]).sum()
    }
}
fn reduce(k: usize) {
    let m = Model { h: holes(k), acts: table(&moves()) };
    let n = m.n();
    let full = m.windows(R, vec![0.; n]);
    let best = -m.h.start.iter().enumerate().map(|(i, p)| p * full[R].0[i * M]).sum::<f64>();
    println!("k={k} optimum for 100 digs {best:.4}");
    for r in [1, 2, 3, 4, 5, 6, 9, 12, 18, 27] {
        let (lo, hi) = full[r].0.iter().zip(&full[r - 1].0).map(|(a, b)| b - a).fold((9e9f64, -9e9f64), |x, y| (x.0.min(y), x.1.max(y)));
        println!("window {r:2}: cost of the last added dig varies by {:.2e} across states", hi - lo);
    }
    for w in [1, 2, 3, 4, 6, 9] { println!("rolling window of {w} digs: +{:.4}", m.mean(|r| &full[w.min(r)].1) - best) }
    let left = |r: usize| (9 - (R - r) % 9).min(r);
    println!("separate 9-dig blocks, exit ignored: +{:.4}", m.mean(|r| &full[left(r)].1) - best);
    // Value of leaving a block in state s, from the far-from-the-end solution.
    let h: Vec<f64> = full[60].0.iter().map(|x| x - full[60].0[0]).collect();
    let exact = m.windows(9, h.clone());
    println!("separate 9-dig blocks + full exit value: +{:.4}", m.mean(|r| if r <= R % 9 { &full[r].1 } else { &exact[left(r)].1 }) - best);
    // The seam before the final partial block needs its own near-the-end value.
    let last = m.windows(9, full[R % 9].0.clone());
    println!("  same, with the true value at the final seam: +{:.6}", m.mean(|r| if r <= R % 9 { &full[r].1 } else if r <= R % 9 + 9 { &last[left(r)].1 } else { &exact[left(r)].1 }) - best);
    // Low-dimensional exit values: average h within classes of (row, holes).
    let class = |kind: usize, i: usize| { let (s, t) = (i % M, m.h.tup[i / M]);
        let runs = (!s & F & !((!s & F) << 1)).count_ones() as usize;
        let shut = (s >> t[0] & 1) + if k > 1 { 2 * (s >> t[1] & 1) } else { 0 };
        let fill = s.count_ones() as usize;
        match kind { 0 => fill, 1 => shut, 2 => shut * 11 + fill, _ => (shut * 11 + fill) * 7 + runs } };
    for (kind, name) in ["cells filled", "upcoming holes blocked", "cells + blocked", "cells + blocked + gap count"].iter().enumerate() {
        let mut a = std::collections::BTreeMap::new();
        for i in 0..n { let x = a.entry(class(kind, i)).or_insert((0., 0.)); x.0 += h[i]; x.1 += 1. }
        let end = (0..n).map(|i| { let x = a[&class(kind, i)]; x.0 / x.1 }).collect();
        let w = m.windows(9, end);
        println!("separate 9-dig blocks + exit by {name} ({} numbers): +{:.4}", a.len(), m.mean(|r| if r <= R % 9 { &full[r].1 } else { &w[left(r)].1 }) - best);
    }
}
fn main() {
    let a: Vec<usize> = std::env::args().skip(1).map(|x| x.parse().unwrap()).collect();
    if a.len() == 1 { return reduce(a[0]) }
    let (k, long, short) = (a[0], a[1], a[2]);
    let m = Model { h: holes(k), acts: table(&moves()) };
    println!("policy,beta,locks,cdf");
    for beta in [0., 0.25, 0.5, 1., 1.5, 2., 3.] {
        let (p, g) = m.stationary(beta);
        let c = m.law(&p, long);
        eprintln!("k {k} beta {beta} gain {g:.9} covered {:.9}", c[long]);
        for (i, x) in c.iter().enumerate() { println!("stationary,{beta},{i},{x:e}") }
    }
    for (i, x) in m.best(short).iter().enumerate() { println!("best,,{i},{x:e}") }
}
#[test]
fn best_dominates_every_stationary_policy() {
    let m = Model { h: holes(1), acts: table(&moves()) };
    let b = m.best(130);
    for beta in [0., 1.] { let c = m.law(&m.stationary(beta).0, 130); for i in 0..=130 { assert!(b[i] >= c[i] * (1. - 1e-12)) } }
}
