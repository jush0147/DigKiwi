//! Hybrid Stage-1 Convex Pattern Tables + Stage-2 Residual MLP distiller for Open League.
//! Supports both weighted MSE and Listwise Softmax Policy Distillation (KL over sibling moves per lock + MSE anchor).
//! Usage: cargo run --release -p blockfish --features exit-study --example train_hybrid -- NET H1 H2 OUT_PREFIX [EPOCHS] [LOCKS_PER_THREAD] [MODE:mse|kl]
use blockfish::ai::exit::{arena::{Lessons, View, I, O, S, Z}, Net};
use std::cell::RefCell;
use std::time::Instant;

const D_BIN: usize = 152;
const D: usize = 180;

const OFF_T0: usize = 0;       // 256
const OFF_T1: usize = 256;     // 128
const OFF_T2: usize = 384;     // 100
const OFF_T3: usize = 484;     // 448
const OFF_T4: usize = 932;     // 448
const OFF_T5: usize = 1380;    // 512
const OFF_T6: usize = 1892;    // 160
const OFF_T7: usize = 2052;    // 160
const OFF_T8: usize = 2212;    // 184
const OFF_T9: usize = 2396;    // 184
const N_TAB: usize = 2580;

#[inline] fn rev10(x: u16) -> u16 { x.reverse_bits() >> 6 }
#[inline] fn mp(p: usize) -> usize { match p { 3 => 4, 4 => 3, 5 => 6, 6 => 5, x => x } }
#[inline] fn co(x: u16) -> u32 { x.count_ones() }

#[inline]
fn short_core(v: &View) -> f32 {
    let r = v.rows();
    let mut ab = [0u16; 7];
    for y in (0..6).rev() { ab[y] = ab[y + 1] | r[y]; }
    let (mut cr, mut cb, mut bk, mut rt, mut pn) = (0u32, 0u16, 0u32, 0u32, 0u32);
    for y in 0..6 {
        let c = !r[y] & 1023 & ab[y + 1];
        cr += (c != 0) as u32;
        bk += co(r[y] & cb);
        cb |= c;
        let w = (r[y] << 1) | 2049;
        rt += co((w ^ (w >> 1)) & 2047);
        if y < 3 { pn += co(!r[y] & 1023 & ((r[y] << 1) | 1) & ((r[y] >> 1) | 512)); }
    }
    let wk = |i: usize| v.hole(i).map_or(0., |c| (0..6).filter(|&y| v.at(c, y)).map(|y| 10 - co(r[y])).sum::<u32>() as f32);
    let p0 = v.hole(0).map_or(true, |c| v.at(c, 0)) as u8 as f32;
    0.0989 * bk as f32 + 0.3861 * cr as f32 + 0.0926 * rt as f32 + 0.1552 * pn as f32
        + 0.0431 * wk(0) + 0.0419 * wk(1) + 0.4097 * p0
}

#[inline]
fn bin_f(val: f32, lo: f32, hi: f32, n: usize) -> usize {
    let t = ((val - lo) / (hi - lo) * n as f32).floor() as i32;
    t.clamp(0, n as i32 - 1) as usize
}

fn extract_all(v: &View) -> (f32, Vec<u16>, [f32; D]) {
    let mut hc = [10usize; 4];
    for i in 0..4 { if let Some(c) = v.hole(i) { hc[i] = c; } }
    let flip = hc[0] < 10 && hc[0] >= 5;
    let rr = v.rows();
    let mut r = [0u16; 6];
    for y in 0..6 { r[y] = if flip { rev10(rr[y]) } else { rr[y] }; }
    let rp0 = hc[0] >= 10 || (rr[0] >> hc[0] & 1 != 0);

    let s0 = short_core(v);
    let (mut hb, mut bb, mut bn, mut bd, mut bg) = (s0, s0, 0u32, 0u32, 0f32);
    let (mut rd, mut rg) = ([false; 7], [0f32; 7]);
    let mut best_dig = s0;
    if !rp0 {
        let mut bs = 0f32;
        for p in 0..7 {
            let (ih, ib) = (p == v.hold, v.may_come(p));
            if !ih && !ib { continue; }
            let mut best = f32::INFINITY;
            v.digging(p, |w| best = best.min(short_core(&w) - 1.0));
            if best.is_finite() {
                rd[p] = true;
                let g = (s0 - best).clamp(-3.0, 4.0);
                rg[p] = g;
                bg = bg.max(g);
                best_dig = best_dig.min(best);
                if ih { hb = hb.min(best); }
            }
            if ib {
                bn += 1;
                if best.is_finite() { bd += 1; bs += best.min(s0); } else { bs += s0; }
            }
        }
        bb = bs / bn.max(1) as f32;
    } else {
        for p in 0..7 { if v.may_come(p) { bn += 1; } }
    }

    if flip { for c in &mut hc { if *c < 10 { *c = 9 - *c; } } }
    let hd = if flip { mp(v.hold) } else { v.hold };
    let (mut fbag, mut dg, mut gn) = (0u8, [false; 7], [0f32; 7]);
    for p in 0..7 {
        let m = if flip { mp(p) } else { p };
        if v.may_come(p) { fbag |= 1 << m; }
        dg[m] = rd[p];
        gn[m] = rg[p];
    }

    let mut ab = [0u16; 7];
    for y in (0..6).rev() { ab[y] = ab[y + 1] | r[y]; }
    let (mut cr, mut ct, mut cb, mut bk, mut cw, mut rt, mut pn) = (0u32, 0u32, 0u16, 0u32, 0u32, 0u32, 0u32);
    for y in 0..6 {
        let c = !r[y] & 1023 & ab[y + 1];
        if c != 0 { cr += 1; ct += co(c); }
        let b = r[y] & cb;
        if b != 0 { bk += co(b); cw += 10 - co(r[y]); }
        cb |= c;
        let w = (r[y] << 1) | 2049;
        rt += co((w ^ (w >> 1)) & 2047);
        if y < 3 { pn += co(!r[y] & 1023 & ((r[y] << 1) | 1) & ((r[y] >> 1) | 512)); }
    }
    let mut h = [0usize; 10];
    for c in 0..10 { for y in (0..6).rev() { if r[y] >> c & 1 != 0 { h[c] = y + 1; break; } } }
    let w3 = (0..10).filter(|&c| (if c > 0 { h[c - 1] } else { 6 }).min(if c < 9 { h[c + 1] } else { 6 }).saturating_sub(h[c]) >= 3).count();
    let wk = |i: usize| if hc[i] >= 10 { 0. } else { (0..6).filter(|&y| r[y] >> hc[i] & 1 != 0).map(|y| 10 - co(r[y])).sum::<u32>() as f32 };
    let dep0 = if hc[0] < 10 { (0..6).filter(|&y| r[y] >> hc[0] & 1 != 0).map(|y| co(!r[y] & 1023 & ab[y + 1])).sum::<u32>() as f32 } else { 0. };
    let (w0, w1, w2) = (wk(0), wk(1), wk(2));

    let mut tab = Vec::with_capacity(52);
    for y in 0..5 {
        let band = y.min(3);
        let (r0, r1) = (r[y] as usize, r[y + 1] as usize);
        for c in 0..8 {
            let pat = ((r0 >> c) & 7) | (((r1 >> c) & 7) << 3);
            if pat != 0 { tab.push((OFF_T0 + band * 64 + pat) as u16); }
        }
    }
    for hi in 0..2 {
        if hc[hi] < 10 {
            let c = hc[hi];
            let mut bits = 0usize;
            for y in 0..6 { bits |= ((r[y] >> c & 1) as usize) << y; }
            tab.push((OFF_T1 + hi * 64 + bits) as u16);
        }
    }
    let h0 = if hc[0] < 10 { h[hc[0]].min(4) } else { 4 };
    let h1 = if hc[1] < 10 { h[hc[1]].min(4) } else { 4 };
    let h2 = if hc[2] < 10 { h[hc[2]].min(3) } else { 3 };
    tab.push((OFF_T2 + h0 * 20 + h1 * 4 + h2) as u16);
    let w0r = ((r[0] as usize) << 2) | 0x7003;
    let w1r = ((r[1] as usize) << 2) | 0x7003;
    if hc[0] < 10 {
        let s = hc[0] + 1;
        tab.push((OFF_T3 + hd * 64 + (((w0r >> s) & 7) | (((w1r >> s) & 7) << 3))) as u16);
        tab.push((OFF_T5 + (((w0r >> hc[0]) & 15) | (((w1r >> hc[0]) & 15) << 4))) as u16);
    }
    if hc[1] < 10 {
        let s = hc[1] + 1;
        tab.push((OFF_T4 + hd * 64 + (((w0r >> s) & 7) | (((w1r >> s) & 7) << 3))) as u16);
        tab.push((OFF_T5 + 256 + (((w0r >> hc[1]) & 15) | (((w1r >> hc[1]) & 15) << 4))) as u16);
    }
    if hc[0] < 10 && hc[1] < 10 {
        tab.push((OFF_T6 + hc[0].abs_diff(hc[1]).min(9) * 16 + h0.min(3) * 4 + h1.min(3)) as u16);
    }
    tab.push((OFF_T7 + bin_f(hb, -0.5, 6.5, 48)) as u16);
    tab.push((OFF_T7 + 48 + bin_f(bb, -0.5, 6.5, 48)) as u16);
    tab.push((OFF_T7 + 96 + bin_f(best_dig, -0.5, 6.5, 32)) as u16);
    tab.push((OFF_T7 + 128 + bin_f(s0, 0.0, 7.0, 32)) as u16);
    tab.push((OFF_T8 + (fbag as usize & 127)) as u16);
    let bm = ((fbag >> I) & 1) | (((fbag >> O) & 1) << 1) | ((((fbag >> S) | (fbag >> Z)) & 1) << 2);
    tab.push((OFF_T8 + 128 + hd * 8 + bm as usize) as u16);
    let wb0 = ((w0 as usize) / 2).min(9);
    let wb1 = ((w1 as usize) / 2).min(9);
    tab.push((OFF_T9 + wb0 * 10 + wb1) as u16);
    tab.push((OFF_T9 + 100 + (cr as usize).min(6) * 12 + (bk as usize).min(11)) as u16);

    let mut x = [0.0f32; D];
    for y in 0..6 {
        let mut bits = r[y];
        while bits != 0 {
            let c = bits.trailing_zeros() as usize;
            bits &= bits - 1;
            x[y * 10 + c] = 1.0;
        }
    }
    for (hi, bs) in [(0usize, 60usize), (1usize, 75usize)] {
        if hc[hi] < 10 {
            let c = hc[hi];
            for y in 0..3 {
                let pt = (((r[y] as u32) << 2) | 0x7003) >> c & 31;
                for dx in 0..5 { if pt >> dx & 1 != 0 { x[bs + y * 5 + dx] = 1.0; } }
            }
        }
    }
    x[90 + hc[0].min(5)] = 1.0;
    for i in 1..4 { x[96 + (i - 1) * 11 + hc[i]] = 1.0; }
    x[129 + hd] = 1.0;
    for p in 0..7 {
        if fbag >> p & 1 != 0 { x[136 + p] = 1.0; }
        if dg[p] { x[143 + p] = 1.0; }
    }
    if dg[hd] { x[150] = 1.0; }
    if hc[0] < 10 && hc[1] < 10 && hc[0].abs_diff(hc[1]) == 1 { x[151] = 1.0; }

    x[152] = v.cells() as f32 / 30.0;
    x[153] = ct as f32 / 10.0;
    x[154] = bk as f32 / 10.0;
    x[155] = cr as f32 / 6.0;
    x[156] = cw as f32 / 30.0;
    x[157] = rt as f32 / 30.0;
    x[158] = pn as f32 / 6.0;
    x[159] = w0 / 20.0;
    x[160] = w1 / 20.0;
    x[161] = w2 / 20.0;
    x[162] = rp0 as u8 as f32;
    x[163] = (hc[1] >= 10 || (r[0] >> hc[1] & 1 != 0)) as u8 as f32;
    x[164] = *h.iter().max().unwrap() as f32 / 6.0;
    x[165] = w3 as f32 / 3.0;
    x[166] = dep0 / 5.0;
    x[167] = bd as f32 / bn.max(1) as f32;
    x[168] = s0 / 5.0;
    x[169] = hb / 5.0;
    x[170] = bb / 5.0;
    x[171] = (s0 - hb) / 3.0;
    x[172] = bg / 3.0;
    for p in 0..7 { x[173 + p] = gn[p] / 3.0; }

    let pp = (v.hold == O || v.hold == S || v.hold == Z) as i32
        + v.may_come(O) as i32 - v.may_come(I) as i32;
    let base = 0.4561 * hb + 0.4546 * bb + 0.2666 * pp as f32;
    (base, tab, x)
}

thread_local! {
    static BUF: RefCell<Vec<(f32, Vec<u16>, [f32; D])>> = const { RefCell::new(Vec::new()) };
}

fn collect_cb(v: &View) -> f32 {
    let tx = extract_all(v);
    BUF.with(|b| b.borrow_mut().push(tx));
    0.0
}

struct Sample {
    base: f32,
    tab: Vec<u16>,
    x: [f32; D],
    stage1: f32,
    y: f32,
    w: f32,
    rel_dig: f32, // 0.0 or 1.0 within lock group
}

/// Returns (samples, lock_ranges) where each range (start..end) is one lock's sibling moves.
fn collect(net: &Net, seed: u64, locks: usize) -> (Vec<Sample>, Vec<(usize, usize)>) {
    let l = Lessons::new(net, seed, locks);
    BUF.with(|b| b.borrow_mut().clear());
    let _ = l.ask(collect_cb);
    let xs = BUF.with(|b| std::mem::take(&mut *b.borrow_mut()));

    // Group consecutive samples belonging to the same lock using exact signature:
    // w = exp(best - (y - dig)) => y + ln(w) = best + dig => (y + ln(w)).rem_euclid(1.0) == best.rem_euclid(1.0).
    let mut samples = Vec::with_capacity(xs.len());
    let mut groups = Vec::new();
    let mut cur_start = 0usize;
    let mut cur_sig: Option<f64> = None;
    let mut cur_bpds: Vec<f64> = Vec::new();

    let flush = |samples: &mut Vec<Sample>, groups: &mut Vec<(usize, usize)>, start: usize, bpds: &mut Vec<f64>| {
        let end = samples.len();
        if end > start {
            let min_bpd = bpds.iter().copied().fold(f64::INFINITY, f64::min);
            for (s, &bpd) in samples[start..end].iter_mut().zip(bpds.iter()) {
                s.rel_dig = (bpd - min_bpd).round().clamp(0.0, 1.0) as f32;
            }
            if end - start >= 2 {
                groups.push((start, end));
            }
        }
        bpds.clear();
    };

    for ((base, tab, x), s) in xs.into_iter().zip(&l.said) {
        if s[1] < 1e-6 { continue; }
        let bpd = s[0] + s[1].ln();
        let sig = bpd.rem_euclid(1.0);
        let same = cur_sig.map_or(false, |ps| {
            let d = (sig - ps).abs();
            d.min(1.0 - d) < 1e-4
        });
        if !same {
            flush(&mut samples, &mut groups, cur_start, &mut cur_bpds);
            cur_start = samples.len();
            cur_sig = Some(sig);
        }
        samples.push(Sample { base, tab, x, stage1: 0.0, y: s[0] as f32, w: s[1] as f32, rel_dig: 0.0 });
        cur_bpds.push(bpd);
    }
    flush(&mut samples, &mut groups, cur_start, &mut cur_bpds);
    (samples, groups)
}

fn q_to_byte(q: i32) -> u8 {
    let idx = (q.clamp(-45, 45) + 45) as u8;
    let b = 35 + idx;
    if b >= 92 { b + 1 } else { b }
}
fn byte_to_q(b: u8) -> f32 { (if b > 92 { b - 36 } else { b - 35 }) as f32 - 45.0 }
fn quantize_slice(w: &[f32]) -> (f32, Vec<u8>, Vec<f32>) {
    let max_abs = w.iter().map(|x| x.abs()).fold(1e-6f32, f32::max);
    let scale = max_abs / 45.0;
    let mut bytes = Vec::with_capacity(w.len());
    let mut dq = Vec::with_capacity(w.len());
    for &v in w {
        let q = (v / scale).round().clamp(-45., 45.) as i32;
        let b = q_to_byte(q);
        bytes.push(b);
        dq.push(byte_to_q(b) * scale);
    }
    (scale, bytes, dq)
}

fn fit_stage1(train: &[Sample], lam: f64, iters: usize) -> (f64, Vec<f64>) {
    let n = N_TAB + 1;
    let apply_atwa = |v: &[f64]| -> Vec<f64> {
        let sub = (train.len() + 3) / 4;
        let parts: Vec<Vec<f64>> = std::thread::scope(|sc| {
            let hs: Vec<_> = train.chunks(sub.max(1)).map(|part| sc.spawn(move || {
                let mut out = vec![0.0f64; n];
                let bv = v[N_TAB];
                for s in part {
                    if s.w < 1e-3 { continue; }
                    let mut dot = bv;
                    for &k in &s.tab { dot += v[k as usize]; }
                    let wd = s.w as f64 * dot;
                    out[N_TAB] += wd;
                    for &k in &s.tab { out[k as usize] += wd; }
                }
                out
            })).collect();
            hs.into_iter().map(|h| h.join().unwrap()).collect()
        });
        let mut out = vec![0.0f64; n];
        for p in parts { for i in 0..n { out[i] += p[i]; } }
        for i in 0..N_TAB { out[i] += lam * v[i]; }
        out
    };
    let mut b = vec![0.0f64; n];
    for s in train {
        if s.w < 1e-3 { continue; }
        let wy = s.w as f64 * (s.y - s.base) as f64;
        b[N_TAB] += wy;
        for &k in &s.tab { b[k as usize] += wy; }
    }
    let mut x = vec![0.0f64; n];
    let mut r = b;
    let mut p = r.clone();
    let mut rsold: f64 = r.iter().map(|v| v * v).sum();
    for _ in 0..iters {
        let ap = apply_atwa(&p);
        let pap: f64 = p.iter().zip(&ap).map(|(a, b)| a * b).sum();
        if pap <= 1e-18 { break; }
        let alpha = rsold / pap;
        for i in 0..n { x[i] += alpha * p[i]; r[i] -= alpha * ap[i]; }
        let rsnew: f64 = r.iter().map(|v| v * v).sum();
        if rsnew.sqrt() < 1e-5 { break; }
        let beta = rsnew / rsold;
        for i in 0..n { p[i] = r[i] + beta * p[i]; }
        rsold = rsnew;
    }
    let bias = x[N_TAB];
    x.truncate(N_TAB);
    (bias, x)
}

struct Mlp { h1: usize, h2: usize, w1: Vec<f32>, b1: Vec<f32>, w2: Vec<f32>, b2: Vec<f32>, w3: Vec<f32>, b3: f32 }
impl Mlp {
    fn new(h1: usize, h2: usize, seed: u64) -> Self {
        let mut s = seed;
        let mut randn = || {
            let mut sum = 0.0f32;
            for _ in 0..12 { s ^= s << 13; s ^= s >> 7; s ^= s << 17; sum += (s >> 40) as f32 / (1u64 << 24) as f32; }
            sum - 6.0
        };
        let s1 = (2.0 / D as f32).sqrt();
        let w1 = (0..D * h1).map(|_| randn() * s1).collect();
        let b1 = vec![0.0; h1];
        let s2 = (2.0 / h1 as f32).sqrt();
        let s3 = (1.0 / h2 as f32).sqrt();
        Self { h1, h2, w1, b1, w2: (0..h1 * h2).map(|_| randn() * s2).collect(), b2: vec![0.0; h2], w3: (0..h2).map(|_| randn() * s3).collect(), b3: 0.0 }
    }
    fn quantized_copy(&self) -> (Self, [f32; 7], Vec<u8>) {
        let (sw1a, bw1a, mut qw1) = quantize_slice(&self.w1[..D_BIN * self.h1]);
        let (sw1b, bw1b, qw1b) = quantize_slice(&self.w1[D_BIN * self.h1..]);
        qw1.extend(qw1b);
        let (sb1, bb1, qb1) = quantize_slice(&self.b1);
        let (sw2, bw2, qw2) = quantize_slice(&self.w2);
        let (sb2, bb2, qb2) = quantize_slice(&self.b2);
        let (sw3, bw3, qw3) = quantize_slice(&self.w3);
        let mut all = Vec::new();
        all.extend(&bw1a); all.extend(&bw1b); all.extend(&bb1); all.extend(&bw2); all.extend(&bb2); all.extend(&bw3);
        (Mlp { h1: self.h1, h2: self.h2, w1: qw1, b1: qb1, w2: qw2, b2: qb2, w3: qw3, b3: self.b3 }, [sw1a, sw1b, sb1, sw2, sb2, sw3, self.b3], all)
    }
    fn forward(&self, x: &[f32; D], a1: &mut [f32], a2: &mut [f32]) -> f32 {
        for j in 0..self.h1 {
            let mut sum = self.b1[j];
            for i in 0..D { if x[i] != 0.0 { sum += x[i] * self.w1[i * self.h1 + j]; } }
            a1[j] = sum.max(0.0);
        }
        let mut out = self.b3;
        for k in 0..self.h2 {
            let mut sum = self.b2[k];
            for j in 0..self.h1 { if a1[j] != 0.0 { sum += a1[j] * self.w2[j * self.h2 + k]; } }
            let act = sum.max(0.0);
            a2[k] = act;
            out += act * self.w3[k];
        }
        out
    }
    /// Returns (R2, RMSE, top1_acc, mean_1step_regret)
    fn eval(&self, data: &[Sample], groups: &[(usize, usize)]) -> (f64, f64, f64, f64) {
        let mut a1 = vec![0.0f32; self.h1];
        let mut a2 = vec![0.0f32; self.h2];
        let mut preds = vec![0.0f32; data.len()];
        let (mut wsum, mut wy) = (0.0f64, 0.0f64);
        for (i, s) in data.iter().enumerate() {
            preds[i] = s.stage1 + self.forward(&s.x, &mut a1, &mut a2);
            if s.w >= 1e-3 { wsum += s.w as f64; wy += s.w as f64 * s.y as f64; }
        }
        let mean_y = wy / wsum;
        let (mut num, mut den) = (0.0f64, 0.0f64);
        for (i, s) in data.iter().enumerate() {
            if s.w < 1e-3 { continue; }
            let e = s.y as f64 - preds[i] as f64;
            num += s.w as f64 * e * e;
            let d = s.y as f64 - mean_y;
            den += s.w as f64 * d * d;
        }
        let (mut top1, mut regret) = (0usize, 0.0f64);
        for &(st, en) in groups {
            let mut best_t = (f32::INFINITY, st);
            let mut best_s = (f32::INFINITY, st);
            for i in st..en {
                let ct = data[i].y - data[i].rel_dig;
                let cs = preds[i] - data[i].rel_dig;
                if ct < best_t.0 { best_t = (ct, i); }
                if cs < best_s.0 { best_s = (cs, i); }
            }
            if best_t.1 == best_s.1 { top1 += 1; }
            let chosen_t = data[best_s.1].y - data[best_s.1].rel_dig;
            regret += (chosen_t - best_t.0).max(0.0) as f64;
        }
        (1.0 - num / den, (num / wsum).sqrt(), top1 as f64 / groups.len().max(1) as f64, regret / groups.len().max(1) as f64)
    }
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let net_path = &args[0];
    let h1: usize = args[1].parse().unwrap();
    let h2: usize = args[2].parse().unwrap();
    let out_prefix = &args[3];
    let epochs: usize = args.get(4).map_or(36, |s| s.parse().unwrap());
    let locks_per_thread: usize = args.get(5).map_or(6000, |s| s.parse().unwrap());
    let mode = args.get(6).map_or("kl", |s| s.as_str());

    let t0 = Instant::now();
    let net = &Net::open(net_path);
    println!("Collecting hybrid data ({} locks x 4 train threads + 1500 val, mode={})...", locks_per_thread, mode);
    let (mut train, tr_groups, mut val, va_groups) = std::thread::scope(|s| {
        let ths: Vec<_> = (0..4u64).map(|k| s.spawn(move || collect(net, 101 + k, locks_per_thread))).collect();
        let vh = s.spawn(move || collect(net, 201, 1500));
        let mut tr = Vec::new();
        let mut tg = Vec::new();
        for h in ths {
            let (xs, gs) = h.join().unwrap();
            let off = tr.len();
            for (a, b) in gs { tg.push((a + off, b + off)); }
            tr.extend(xs);
        }
        let (va, vg) = vh.join().unwrap();
        (tr, tg, va, vg)
    });
    println!("Collected {} train ({} locks), {} val ({} locks) in {:.1}s",
        train.len(), tr_groups.len(), val.len(), va_groups.len(), t0.elapsed().as_secs_f64());

    // ---- Stage 1: Exact Convex Ridge over 2,580 table weights (residual over neon_short) ----
    let (bias_f64, tw_f64) = fit_stage1(&train, 15.0, 120);
    let tw_f32: Vec<f32> = tw_f64.iter().map(|&v| v as f32).collect();
    let (s_tab, b_tab, q_tab) = quantize_slice(&tw_f32);
    let tab_str = String::from_utf8(b_tab).unwrap();
    std::fs::write(format!("{}_tab.txt", out_prefix), format!("BIAS={:.7}\nSCALE={:.7}\nBYTES={}\n", bias_f64, s_tab, tab_str)).unwrap();

    for s in &mut train {
        let mut p = s.base + bias_f64 as f32;
        for &k in &s.tab { p += q_tab[k as usize]; }
        s.stage1 = p;
    }
    for s in &mut val {
        let mut p = s.base + bias_f64 as f32;
        for &k in &s.tab { p += q_tab[k as usize]; }
        s.stage1 = p;
    }

    // ---- Stage 2: Residual MLP with Listwise Softmax Policy Distillation (KL + 0.15 MSE) ----
    let mut m = Mlp::new(h1, h2, 42);
    let (s1_r2, s1_rmse, s1_top1, s1_reg) = {
        let z = Mlp { h1: 1, h2: 1, w1: vec![0.; D], b1: vec![0.], w2: vec![0.], b2: vec![0.], w3: vec![0.], b3: 0. };
        z.eval(&val, &va_groups)
    };
    println!("STAGE 1 quant val: R2={:.2}% rmse={:.4} top1={:.2}% regret={:.4} rows", 100. * s1_r2, s1_rmse, 100. * s1_top1, s1_reg);

    let mut m1_w1 = vec![0.0f32; m.w1.len()]; let mut v1_w1 = vec![0.0f32; m.w1.len()];
    let mut m1_b1 = vec![0.0f32; m.b1.len()]; let mut v1_b1 = vec![0.0f32; m.b1.len()];
    let mut m1_w2 = vec![0.0f32; m.w2.len()]; let mut v1_w2 = vec![0.0f32; m.w2.len()];
    let mut m1_b2 = vec![0.0f32; m.b2.len()]; let mut v1_b2 = vec![0.0f32; m.b2.len()];
    let mut m1_w3 = vec![0.0f32; m.w3.len()]; let mut v1_w3 = vec![0.0f32; m.w3.len()];
    let mut m1_b3 = 0.0f32; let mut v1_b3 = 0.0f32;

    let mut gidx: Vec<usize> = (0..tr_groups.len()).collect();
    let mut rng = 0x123456789abcdefu64;
    let gbs = 32usize; // 32 locks per batch (~700 boards)
    let tau = 0.20f32; // softmax temperature in rows
    let mse_w = 0.15f32;
    let mut step = 0usize;
    let qat_start = epochs.saturating_sub(6);

    let mut best_regret = 1e9f64;
    let mut best_stats = (0.0, 0.0, 0.0, 99.0);
    let mut best_scales = [0.0f32; 7];
    let mut best_bytes: Vec<u8> = vec![];

    for ep in 0..epochs {
        for i in (1..gidx.len()).rev() {
            rng ^= rng << 13; rng ^= rng >> 7; rng ^= rng << 17;
            let j = (rng as usize) % (i + 1);
            gidx.swap(i, j);
        }
        let is_qat = ep >= qat_start;
        let lr = if is_qat {
            0.00025 * (1.0 - (ep - qat_start) as f32 / 6.0) + 0.00002
        } else {
            0.003 * 0.5 * (1.0 + (std::f32::consts::PI * ep as f32 / qat_start.max(1) as f32).cos()) + 0.0001
        };
        for gchunk in gidx.chunks(gbs) {
            step += 1;
            let fwd_model = if is_qat { Some(m.quantized_copy().0) } else { None };
            let m_ref = fwd_model.as_ref().unwrap_or(&m);
            let sub = (gchunk.len() + 3) / 4;
            let partials: Vec<(Vec<f32>, Vec<f32>, Vec<f32>, Vec<f32>, Vec<f32>, f32, f32)> = std::thread::scope(|sc| {
                let tr_ref = &train;
                let gr_ref = &tr_groups;
                let hs: Vec<_> = gchunk.chunks(sub.max(1)).map(|part| sc.spawn(move || {
                    let mut a1 = vec![0.0f32; h1];
                    let mut a2 = vec![0.0f32; h2];
                    let mut gw1 = vec![0.0f32; m_ref.w1.len()];
                    let mut gb1 = vec![0.0f32; m_ref.b1.len()];
                    let mut gw2 = vec![0.0f32; m_ref.w2.len()];
                    let mut gb2 = vec![0.0f32; m_ref.b2.len()];
                    let mut gw3 = vec![0.0f32; m_ref.w3.len()];
                    let mut gb3 = 0.0f32;
                    let mut nlocks = 0.0f32;
                    let mut preds = Vec::with_capacity(64);
                    let mut pt = Vec::with_capacity(64);
                    let mut qs = Vec::with_capacity(64);
                    for &gid in part {
                        let (st, en) = gr_ref[gid];
                        nlocks += 1.0;
                        preds.clear();
                        let (mut min_t, mut min_s) = (f32::INFINITY, f32::INFINITY);
                        for i in st..en {
                            let s = &tr_ref[i];
                            let p = s.stage1 + m_ref.forward(&s.x, &mut a1, &mut a2);
                            preds.push(p);
                            let ct = s.y - s.rel_dig;
                            let cs = p - s.rel_dig;
                            if ct < min_t { min_t = ct; }
                            if cs < min_s { min_s = cs; }
                        }
                        pt.clear(); qs.clear();
                        let (mut zt, mut zs) = (0.0f32, 0.0f32);
                        for (idx_k, i) in (st..en).enumerate() {
                            let s = &tr_ref[i];
                            let et = (-(s.y - s.rel_dig - min_t) / tau).exp();
                            let es = (-(preds[idx_k] - s.rel_dig - min_s) / tau).exp();
                            pt.push(et); zt += et;
                            qs.push(es); zs += es;
                        }
                        for (idx_k, i) in (st..en).enumerate() {
                            let s = &tr_ref[i];
                            let p = s.stage1 + m_ref.forward(&s.x, &mut a1, &mut a2);
                            let d_kl = (pt[idx_k] / zt) - (qs[idx_k] / zs);
                            let d_mse = 2.0 * s.w * (p - s.y);
                            let d_out = if mode == "kl" { d_kl + mse_w * d_mse } else { d_mse };
                            gb3 += d_out;
                            let mut d_a1 = [0.0f32; 128];
                            for k in 0..h2 {
                                if a2[k] > 0.0 {
                                    gw3[k] += d_out * a2[k];
                                    let d_z2 = d_out * m_ref.w3[k];
                                    gb2[k] += d_z2;
                                    for j in 0..h1 {
                                        if a1[j] > 0.0 {
                                            gw2[j * h2 + k] += d_z2 * a1[j];
                                            d_a1[j] += d_z2 * m_ref.w2[j * h2 + k];
                                        }
                                    }
                                }
                            }
                            for j in 0..h1 {
                                if a1[j] > 0.0 {
                                    let d_z1 = d_a1[j];
                                    gb1[j] += d_z1;
                                    for fi in 0..D {
                                        if s.x[fi] != 0.0 { gw1[fi * h1 + j] += d_z1 * s.x[fi]; }
                                    }
                                }
                            }
                        }
                    }
                    (gw1, gb1, gw2, gb2, gw3, gb3, nlocks)
                })).collect();
                hs.into_iter().map(|h| h.join().unwrap()).collect()
            });
            let mut g_w1 = vec![0.0f32; m.w1.len()];
            let mut g_b1 = vec![0.0f32; m.b1.len()];
            let mut g_w2 = vec![0.0f32; m.w2.len()];
            let mut g_b2 = vec![0.0f32; m.b2.len()];
            let mut g_w3 = vec![0.0f32; m.w3.len()];
            let (mut g_b3, mut nlocks) = (0.0f32, 0.0f32);
            for (pw1, pb1, pw2, pb2, pw3, pb3, nl) in partials {
                for i in 0..g_w1.len() { g_w1[i] += pw1[i]; }
                for i in 0..g_b1.len() { g_b1[i] += pb1[i]; }
                for i in 0..g_w2.len() { g_w2[i] += pw2[i]; }
                for i in 0..g_b2.len() { g_b2[i] += pb2[i]; }
                for i in 0..g_w3.len() { g_w3[i] += pw3[i]; }
                g_b3 += pb3;
                nlocks += nl;
            }
            let inv = 1.0 / nlocks.max(1.0);
            let b1c = 1.0 - 0.9f32.powi(step as i32);
            let b2c = 1.0 - 0.999f32.powi(step as i32);
            let adam = |p: &mut [f32], g: &[f32], mm: &mut [f32], vv: &mut [f32], wd: f32| {
                for i in 0..p.len() {
                    let gi = g[i] * inv + wd * p[i];
                    mm[i] = 0.9 * mm[i] + 0.1 * gi;
                    vv[i] = 0.999 * vv[i] + 0.001 * gi * gi;
                    p[i] -= lr * (mm[i] / b1c) / ((vv[i] / b2c).sqrt() + 1e-8);
                }
            };
            adam(&mut m.w1, &g_w1, &mut m1_w1, &mut v1_w1, 1e-4);
            adam(&mut m.b1, &g_b1, &mut m1_b1, &mut v1_b1, 0.0);
            adam(&mut m.w2, &g_w2, &mut m1_w2, &mut v1_w2, 1e-4);
            adam(&mut m.b2, &g_b2, &mut m1_b2, &mut v1_b2, 0.0);
            adam(&mut m.w3, &g_w3, &mut m1_w3, &mut v1_w3, 1e-4);
            let gi = g_b3 * inv;
            m1_b3 = 0.9 * m1_b3 + 0.1 * gi;
            v1_b3 = 0.999 * v1_b3 + 0.001 * gi * gi;
            m.b3 -= lr * (m1_b3 / b1c) / ((v1_b3 / b2c).sqrt() + 1e-8);
        }
        if is_qat || (ep + 1) % 5 == 0 || ep + 1 == epochs {
            let (qm, sc, bs_bytes) = m.quantized_copy();
            let st_q = qm.eval(&val, &va_groups);
            if st_q.3 < best_regret {
                best_regret = st_q.3;
                best_stats = st_q;
                best_scales = sc;
                best_bytes = bs_bytes;
            }
            if (ep + 1) % 5 == 0 || ep + 1 == epochs || ep == qat_start || st_q.3 == best_regret {
                println!("ep {:2}/{}{}: quant R2={:.2}% rmse={:.4} top1={:.2}% regret={:.4} (best={:.4}) ({:.1}s)",
                    ep + 1, epochs, if is_qat { " [QAT]" } else { "" }, 100. * st_q.0, st_q.1, 100. * st_q.2, st_q.3, best_regret, t0.elapsed().as_secs_f64());
            }
        }
    }

    println!("FINAL BEST [{}]: R2={:.2}% rmse={:.4} top1={:.2}% regret={:.4} (total weight bytes={})",
        mode, 100. * best_stats.0, best_stats.1, 100. * best_stats.2, best_stats.3, N_TAB + best_bytes.len());
    let s = String::from_utf8(best_bytes).unwrap();
    let meta = format!("SCALES=[{:.7},{:.7},{:.7},{:.7},{:.7},{:.7},{:.7}]\nBYTES={}\n",
        best_scales[0], best_scales[1], best_scales[2], best_scales[3], best_scales[4], best_scales[5], best_scales[6], s);
    std::fs::write(format!("{}_mlp.txt", out_prefix), meta).unwrap();
}
