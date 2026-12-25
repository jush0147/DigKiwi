//! Distill small.bin+dense.bin into a compact <16 KB residual MLP:
//!   V(v) = base_bellman(v) + MLP(180 -> H1 -> H2 -> 1)
//! where base_bellman(v) is neon_short's 1-ply Clean-Dig Bellman estimate (~80% R2),
//! and the 180-dim input combines L/R-canonical board cells, hole(0..1) 5x3 patches,
//! plug-gated 1-ply clean-dig gains for hold & unseen bag, and 16 global physics features.
//! Usage: cargo run --release -p blockfish --features exit-study --example train_open -- NET H1 H2 OUT_PATH [EPOCHS] [LOCKS_PER_THREAD]
use blockfish::ai::exit::{arena::{Lessons, View, I, O, S, Z}, Net};
use std::cell::RefCell;
use std::time::Instant;

const D_BIN: usize = 152;
const D: usize = 180;

#[inline]
fn rev10(x: u16) -> u16 {
    x.reverse_bits() >> 6
}

#[inline]
fn mirror_piece(p: usize) -> usize {
    match p { 3 => 4, 4 => 3, 5 => 6, 6 => 5, x => x }
}

/// Fast static core from neon_short (used for 1-ply Clean-Dig Bellman).
#[inline]
fn short_core(v: &View) -> f32 {
    let r = v.rows();
    let mut above = [0u16; 7];
    for y in (0..6).rev() { above[y] = above[y + 1] | r[y]; }
    let (mut cr, mut cb, mut bk, mut rt, mut pn) = (0u32, 0u16, 0u32, 0u32, 0u32);
    for y in 0..6 {
        let c = !r[y] & 1023 & above[y + 1];
        cr += (c != 0) as u32;
        bk += (r[y] & cb).count_ones();
        cb |= c;
        let w = (r[y] << 1) | 2049;
        rt += ((w ^ (w >> 1)) & 2047).count_ones();
        if y < 3 { pn += (!r[y] & 1023 & ((r[y] << 1) | 1) & ((r[y] >> 1) | 512)).count_ones(); }
    }
    let wk = |i: usize| v.hole(i).map_or(0., |c| (0..6).filter(|&y| v.at(c, y)).map(|y| 10 - r[y].count_ones()).sum::<u32>() as f32);
    let p0 = v.hole(0).map_or(true, |c| v.at(c, 0)) as u8 as f32;
    0.0989 * bk as f32 + 0.3861 * cr as f32 + 0.0926 * rt as f32 + 0.1552 * pn as f32
        + 0.0431 * wk(0) + 0.0419 * wk(1) + 0.4097 * p0
}

/// Extract (base_bellman, 180-dim canonical feature vector) from official `View`.
pub fn extract_view(v: &View) -> (f32, [f32; D]) {
    let mut hcol = [10usize; 4];
    for i in 0..4 {
        if let Some(c) = v.hole(i) { hcol[i] = c; }
    }
    let flip = hcol[0] < 10 && hcol[0] >= 5;
    let raw_r = v.rows();
    let mut r = [0u16; 6];
    for y in 0..6 {
        r[y] = if flip { rev10(raw_r[y]) } else { raw_r[y] };
    }
    let raw_plug0 = hcol[0] >= 10 || (raw_r[0] >> hcol[0] & 1 != 0);

    // 1-ply Clean-Dig Bellman ONLY for hold and unseen bag pieces (saves ~36% landings calls!)
    let s0 = short_core(v);
    let (mut hold_best, mut bag_best) = (s0, s0);
    let mut raw_dig = [false; 7];
    let mut raw_gain = [0.0f32; 7];
    let (mut bn, mut bd, mut best_gain) = (0u32, 0u32, 0.0f32);
    if !raw_plug0 {
        let mut bsum = 0.0f32;
        for p in 0..7 {
            let (is_h, in_b) = (p == v.hold, v.may_come(p));
            if !is_h && !in_b { continue; }
            let mut best = f32::INFINITY;
            v.digging(p, |w| best = best.min(short_core(&w) - 1.0));
            if best.is_finite() {
                raw_dig[p] = true;
                let g = (s0 - best).clamp(-3.0, 4.0);
                raw_gain[p] = g;
                best_gain = best_gain.max(g);
                if is_h { hold_best = hold_best.min(best); }
            }
            if in_b {
                bn += 1;
                if best.is_finite() { bd += 1; bsum += best.min(s0); } else { bsum += s0; }
            }
        }
        bag_best = bsum / bn.max(1) as f32;
    } else {
        for p in 0..7 { if v.may_come(p) { bn += 1; } }
    }
    let piece_pen = (v.hold == O || v.hold == S || v.hold == Z) as i32
        + v.may_come(O) as i32 - v.may_come(I) as i32;
    let base = 0.4561 * hold_best + 0.4546 * bag_best + 0.2666 * piece_pen as f32;

    if flip {
        for c in &mut hcol {
            if *c < 10 { *c = 9 - *c; }
        }
    }
    let hold = if flip { mirror_piece(v.hold) } else { v.hold };
    let mut fbag = 0u8;
    let mut digs = [false; 7];
    let mut gains = [0.0f32; 7];
    for p in 0..7 {
        let mp = if flip { mirror_piece(p) } else { p };
        if v.may_come(p) { fbag |= 1 << mp; }
        digs[mp] = raw_dig[p];
        gains[mp] = raw_gain[p];
    }

    let mut x = [0.0f32; D];
    // 0..60: canonical board cells
    for y in 0..6 {
        let mut bits = r[y];
        while bits != 0 {
            let c = bits.trailing_zeros() as usize;
            bits &= bits - 1;
            x[y * 10 + c] = 1.0;
        }
    }
    // 60..75: 5x3 patch around hole(0); 75..90: 5x3 patch around hole(1)
    for (hi, bs) in [(0usize, 60usize), (1usize, 75usize)] {
        if hcol[hi] < 10 {
            let c = hcol[hi];
            for y in 0..3 {
                let pt = (((r[y] as u32) << 2) | 0x7003) >> c & 31;
                for dx in 0..5 {
                    if pt >> dx & 1 != 0 { x[bs + y * 5 + dx] = 1.0; }
                }
            }
        }
    }
    // 90..96: hole(0) (0..=4 or 5=unseen)
    x[90 + hcol[0].min(5)] = 1.0;
    // 96..129: hole(1..3) (11 each)
    for i in 1..4 { x[96 + (i - 1) * 11 + hcol[i]] = 1.0; }
    // 129..136: hold
    x[129 + hold] = 1.0;
    // 136..143: bag; 143..150: digs(p) for p in hold|bag
    for p in 0..7 {
        if fbag >> p & 1 != 0 { x[136 + p] = 1.0; }
        if digs[p] { x[143 + p] = 1.0; }
    }
    if digs[hold] { x[150] = 1.0; }
    if hcol[0] < 10 && hcol[1] < 10 && hcol[0].abs_diff(hcol[1]) == 1 { x[151] = 1.0; }

    // 152..180: 28 continuous features (16 physics + 12 1-ply clean-dig Bellman features!)
    let mut above = [0u16; 7];
    for y in (0..6).rev() { above[y] = above[y + 1] | r[y]; }
    let (mut cr, mut ct, mut cb, mut bk, mut cw, mut rt, mut pn) = (0u32, 0u32, 0u16, 0u32, 0u32, 0u32, 0u32);
    for y in 0..6 {
        let c = !r[y] & 1023 & above[y + 1];
        if c != 0 { cr += 1; ct += c.count_ones(); }
        let b = r[y] & cb;
        if b != 0 { bk += b.count_ones(); cw += 10 - r[y].count_ones(); }
        cb |= c;
        let w = (r[y] << 1) | 2049;
        rt += ((w ^ (w >> 1)) & 2047).count_ones();
        if y < 3 { pn += (!r[y] & 1023 & ((r[y] << 1) | 1) & ((r[y] >> 1) | 512)).count_ones(); }
    }
    let mut h = [0usize; 10];
    for c in 0..10 { for y in (0..6).rev() { if r[y] >> c & 1 != 0 { h[c] = y + 1; break; } } }
    let w3 = (0..10).filter(|&c| (if c > 0 { h[c - 1] } else { 6 }).min(if c < 9 { h[c + 1] } else { 6 }).saturating_sub(h[c]) >= 3).count();
    let wk = |i: usize| if hcol[i] >= 10 { 0. } else { (0..6).filter(|&y| r[y] >> hcol[i] & 1 != 0).map(|y| 10 - r[y].count_ones()).sum::<u32>() as f32 };
    let dep0 = if hcol[0] < 10 { (0..6).filter(|&y| r[y] >> hcol[0] & 1 != 0).map(|y| (!r[y] & 1023 & above[y + 1]).count_ones()).sum::<u32>() as f32 } else { 0. };

    x[152] = v.cells() as f32 / 30.0;
    x[153] = ct as f32 / 10.0;
    x[154] = bk as f32 / 10.0;
    x[155] = cr as f32 / 6.0;
    x[156] = cw as f32 / 30.0;
    x[157] = rt as f32 / 30.0;
    x[158] = pn as f32 / 6.0;
    x[159] = wk(0) / 20.0;
    x[160] = wk(1) / 20.0;
    x[161] = wk(2) / 20.0;
    x[162] = raw_plug0 as u8 as f32;
    x[163] = (hcol[1] >= 10 || (r[0] >> hcol[1] & 1 != 0)) as u8 as f32;
    x[164] = *h.iter().max().unwrap() as f32 / 6.0;
    x[165] = w3 as f32 / 3.0;
    x[166] = dep0 / 5.0;
    x[167] = bd as f32 / bn.max(1) as f32;
    // 1-ply Clean-Dig Bellman values & per-piece dig gains!
    x[168] = s0 / 5.0;
    x[169] = hold_best / 5.0;
    x[170] = bag_best / 5.0;
    x[171] = (s0 - hold_best) / 3.0;
    x[172] = best_gain / 3.0;
    for p in 0..7 { x[173 + p] = gains[p] / 3.0; }
    (base, x)
}

thread_local! {
    static BUF: RefCell<Vec<(f32, [f32; D])>> = const { RefCell::new(Vec::new()) };
}

fn collect_cb(v: &View) -> f32 {
    let bx = extract_view(v);
    BUF.with(|b| b.borrow_mut().push(bx));
    0.0
}

struct Sample {
    x: [f32; D],
    base: f32,
    y: f32, // full teacher target
    w: f32,
}

fn collect(net: &Net, seed: u64, locks: usize) -> Vec<Sample> {
    let l = Lessons::new(net, seed, locks);
    BUF.with(|b| b.borrow_mut().clear());
    let _ = l.ask(collect_cb);
    let xs = BUF.with(|b| std::mem::take(&mut *b.borrow_mut()));
    xs.into_iter().zip(&l.said).filter(|(_, s)| s[1] >= 1e-3).map(|((base, x), s)| Sample { x, base, y: s[0] as f32, w: s[1] as f32 }).collect()
}

fn q_to_byte(q: i32) -> u8 {
    let idx = (q.clamp(-45, 45) + 45) as u8;
    let b = 35 + idx;
    if b >= 92 { b + 1 } else { b }
}

fn byte_to_q(b: u8) -> f32 {
    let idx = if b > 92 { b - 36 } else { b - 35 };
    idx as f32 - 45.0
}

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

struct Mlp {
    h1: usize,
    h2: usize,
    w1: Vec<f32>,
    b1: Vec<f32>,
    w2: Vec<f32>,
    b2: Vec<f32>,
    w3: Vec<f32>,
    b3: f32,
}

impl Mlp {
    fn new(h1: usize, h2: usize, seed: u64) -> Self {
        let mut s = seed;
        let mut randn = || {
            let mut sum = 0.0f32;
            for _ in 0..12 {
                s ^= s << 13; s ^= s >> 7; s ^= s << 17;
                sum += (s >> 40) as f32 / (1u64 << 24) as f32;
            }
            sum - 6.0
        };
        let s1 = (2.0 / D as f32).sqrt();
        let w1 = (0..D * h1).map(|_| randn() * s1).collect();
        let b1 = vec![0.0; h1];
        if h2 > 0 {
            let s2 = (2.0 / h1 as f32).sqrt();
            let s3 = (1.0 / h2 as f32).sqrt();
            Self {
                h1, h2, w1, b1,
                w2: (0..h1 * h2).map(|_| randn() * s2).collect(),
                b2: vec![0.0; h2],
                w3: (0..h2).map(|_| randn() * s3).collect(),
                b3: 0.0,
            }
        } else {
            let s2 = (1.0 / h1 as f32).sqrt();
            Self {
                h1, h2: 0, w1, b1,
                w2: (0..h1).map(|_| randn() * s2).collect(),
                b2: vec![0.0],
                w3: vec![],
                b3: 0.0,
            }
        }
    }

    fn quantized_copy(&self) -> (Self, [f32; 7], Vec<u8>) {
        let (sw1a, bw1a, mut qw1) = quantize_slice(&self.w1[..D_BIN * self.h1]);
        let (sw1b, bw1b, qw1b) = quantize_slice(&self.w1[D_BIN * self.h1..]);
        qw1.extend(qw1b);
        let (sb1, bb1, qb1) = quantize_slice(&self.b1);
        let (sw2, bw2, qw2) = quantize_slice(&self.w2);
        let (sb2, bb2, qb2) = quantize_slice(&self.b2);
        let (sw3, bw3, qw3) = if self.h2 > 0 { quantize_slice(&self.w3) } else { (1.0, vec![], vec![]) };
        let mut all = Vec::new();
        all.extend(&bw1a); all.extend(&bw1b); all.extend(&bb1); all.extend(&bw2); all.extend(&bb2); all.extend(&bw3);
        let qm = Mlp { h1: self.h1, h2: self.h2, w1: qw1, b1: qb1, w2: qw2, b2: qb2, w3: qw3, b3: self.b3 };
        (qm, [sw1a, sw1b, sb1, sw2, sb2, sw3, self.b3], all)
    }

    fn forward(&self, x: &[f32; D], a1: &mut [f32], a2: &mut [f32]) -> f32 {
        for j in 0..self.h1 {
            let mut sum = self.b1[j];
            for i in 0..D {
                if x[i] != 0.0 { sum += x[i] * self.w1[i * self.h1 + j]; }
            }
            a1[j] = sum.max(0.0);
        }
        if self.h2 > 0 {
            let mut out = self.b3;
            for k in 0..self.h2 {
                let mut sum = self.b2[k];
                for j in 0..self.h1 {
                    if a1[j] != 0.0 { sum += a1[j] * self.w2[j * self.h2 + k]; }
                }
                let act = sum.max(0.0);
                a2[k] = act;
                out += act * self.w3[k];
            }
            out
        } else {
            let mut out = self.b2[0];
            for j in 0..self.h1 { out += a1[j] * self.w2[j]; }
            out
        }
    }

    /// Evaluate full prediction `base + forward(x)` against teacher `y`. Returns (R2, weighted RMSE).
    fn eval(&self, data: &[Sample]) -> (f64, f64) {
        let mut a1 = vec![0.0f32; self.h1];
        let mut a2 = vec![0.0f32; self.h2.max(1)];
        let wsum: f64 = data.iter().map(|s| s.w as f64).sum();
        let mean_y: f64 = data.iter().map(|s| s.w as f64 * s.y as f64).sum::<f64>() / wsum;
        let (mut num, mut den) = (0.0f64, 0.0f64);
        for s in data {
            let p = (s.base + self.forward(&s.x, &mut a1, &mut a2)) as f64;
            let e = s.y as f64 - p;
            num += s.w as f64 * e * e;
            let d = s.y as f64 - mean_y;
            den += s.w as f64 * d * d;
        }
        (1.0 - num / den, (num / wsum).sqrt())
    }
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let net_path = &args[0];
    let h1: usize = args[1].parse().unwrap();
    let h2: usize = args[2].parse().unwrap();
    let out_path = &args[3];
    let epochs: usize = args.get(4).map_or(38, |s| s.parse().unwrap());
    let locks_per_thread: usize = args.get(5).map_or(6000, |s| s.parse().unwrap());

    let t0 = Instant::now();
    let net = &Net::open(net_path);
    println!("Collecting V3 Bellman-residual data ({} locks x 4 train threads + 1500 val)...", locks_per_thread);
    let (train, val): (Vec<Sample>, Vec<Sample>) = std::thread::scope(|s| {
        let ths: Vec<_> = (0..4u64).map(|k| s.spawn(move || collect(net, 101 + k, locks_per_thread))).collect();
        let vh = s.spawn(move || collect(net, 201, 1500));
        let mut tr = Vec::new();
        for h in ths { tr.extend(h.join().unwrap()); }
        (tr, vh.join().unwrap())
    });
    println!("Collected {} train, {} val samples in {:.1}s", train.len(), val.len(), t0.elapsed().as_secs_f64());

    let mut m = Mlp::new(h1, h2, 42);
    let n_params = m.w1.len() + m.b1.len() + m.w2.len() + m.b2.len() + m.w3.len() + if h2 > 0 { 1 } else { 0 };
    println!("Residual Model: base + ({} -> {} -> {} -> 1) ({} params)", D, h1, h2, n_params);

    let mut m1_w1 = vec![0.0f32; m.w1.len()]; let mut v1_w1 = vec![0.0f32; m.w1.len()];
    let mut m1_b1 = vec![0.0f32; m.b1.len()]; let mut v1_b1 = vec![0.0f32; m.b1.len()];
    let mut m1_w2 = vec![0.0f32; m.w2.len()]; let mut v1_w2 = vec![0.0f32; m.w2.len()];
    let mut m1_b2 = vec![0.0f32; m.b2.len()]; let mut v1_b2 = vec![0.0f32; m.b2.len()];
    let mut m1_w3 = vec![0.0f32; m.w3.len()]; let mut v1_w3 = vec![0.0f32; m.w3.len()];
    let mut m1_b3 = 0.0f32; let mut v1_b3 = 0.0f32;

    let mut idx: Vec<usize> = (0..train.len()).collect();
    let mut rng = 0x123456789abcdefu64;
    let bs = 512usize;
    let mut step = 0usize;
    let qat_start = epochs.saturating_sub(6);

    let mut best_q_r2 = -1e9f64;
    let mut best_q_rmse = 99.0f64;
    let mut best_scales = [0.0f32; 7];
    let mut best_bytes: Vec<u8> = vec![];

    for ep in 0..epochs {
        for i in (1..idx.len()).rev() {
            rng ^= rng << 13; rng ^= rng >> 7; rng ^= rng << 17;
            let j = (rng as usize) % (i + 1);
            idx.swap(i, j);
        }
        let is_qat = ep >= qat_start;
        let lr = if is_qat {
            0.0003 * (1.0 - (ep - qat_start) as f32 / 6.0) + 0.00003
        } else {
            0.004 * 0.5 * (1.0 + (std::f32::consts::PI * ep as f32 / qat_start.max(1) as f32).cos()) + 0.00015
        };
        for chunk in idx.chunks(bs) {
            step += 1;
            let fwd_model = if is_qat { Some(m.quantized_copy().0) } else { None };
            let m_ref = fwd_model.as_ref().unwrap_or(&m);
            let sub = (chunk.len() + 3) / 4;
            let partials: Vec<(Vec<f32>, Vec<f32>, Vec<f32>, Vec<f32>, Vec<f32>, f32, f32)> = std::thread::scope(|sc| {
                let tr_ref = &train;
                let hs: Vec<_> = chunk.chunks(sub.max(1)).map(|part| sc.spawn(move || {
                    let mut a1 = vec![0.0f32; h1];
                    let mut a2 = vec![0.0f32; h2.max(1)];
                    let mut gw1 = vec![0.0f32; m_ref.w1.len()];
                    let mut gb1 = vec![0.0f32; m_ref.b1.len()];
                    let mut gw2 = vec![0.0f32; m_ref.w2.len()];
                    let mut gb2 = vec![0.0f32; m_ref.b2.len()];
                    let mut gw3 = vec![0.0f32; m_ref.w3.len()];
                    let mut gb3 = 0.0f32;
                    let mut wtot = 0.0f32;
                    for &id in part {
                        let s = &tr_ref[id];
                        wtot += s.w;
                        let pred = s.base + m_ref.forward(&s.x, &mut a1, &mut a2);
                        let d_out = 2.0 * s.w * (pred - s.y);
                        if h2 > 0 {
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
                                    for i in 0..D {
                                        if s.x[i] != 0.0 { gw1[i * h1 + j] += d_z1 * s.x[i]; }
                                    }
                                }
                            }
                        } else {
                            gb2[0] += d_out;
                            for j in 0..h1 {
                                if a1[j] > 0.0 {
                                    gw2[j] += d_out * a1[j];
                                    let d_z1 = d_out * m_ref.w2[j];
                                    gb1[j] += d_z1;
                                    for i in 0..D {
                                        if s.x[i] != 0.0 { gw1[i * h1 + j] += d_z1 * s.x[i]; }
                                    }
                                }
                            }
                        }
                    }
                    (gw1, gb1, gw2, gb2, gw3, gb3, wtot)
                })).collect();
                hs.into_iter().map(|h| h.join().unwrap()).collect()
            });
            let mut g_w1 = vec![0.0f32; m.w1.len()];
            let mut g_b1 = vec![0.0f32; m.b1.len()];
            let mut g_w2 = vec![0.0f32; m.w2.len()];
            let mut g_b2 = vec![0.0f32; m.b2.len()];
            let mut g_w3 = vec![0.0f32; m.w3.len()];
            let (mut g_b3, mut wtot) = (0.0f32, 0.0f32);
            for (pw1, pb1, pw2, pb2, pw3, pb3, pw) in partials {
                for i in 0..g_w1.len() { g_w1[i] += pw1[i]; }
                for i in 0..g_b1.len() { g_b1[i] += pb1[i]; }
                for i in 0..g_w2.len() { g_w2[i] += pw2[i]; }
                for i in 0..g_b2.len() { g_b2[i] += pb2[i]; }
                for i in 0..g_w3.len() { g_w3[i] += pw3[i]; }
                g_b3 += pb3;
                wtot += pw;
            }
            let inv = 1.0 / wtot.max(1e-6);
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
            if h2 > 0 {
                adam(&mut m.w3, &g_w3, &mut m1_w3, &mut v1_w3, 1e-4);
                let gi = g_b3 * inv;
                m1_b3 = 0.9 * m1_b3 + 0.1 * gi;
                v1_b3 = 0.999 * v1_b3 + 0.001 * gi * gi;
                m.b3 -= lr * (m1_b3 / b1c) / ((v1_b3 / b2c).sqrt() + 1e-8);
            }
        }
        if is_qat || (ep + 1) % 5 == 0 || ep + 1 == epochs {
            let (qm, sc, bs_bytes) = m.quantized_copy();
            let (r2_q, rmse_q) = qm.eval(&val);
            if r2_q > best_q_r2 {
                best_q_r2 = r2_q;
                best_q_rmse = rmse_q;
                best_scales = sc;
                best_bytes = bs_bytes;
            }
            if (ep + 1) % 5 == 0 || ep + 1 == epochs || ep == qat_start || r2_q == best_q_r2 {
                let (r2_va, rmse_va) = m.eval(&val);
                println!("ep {:2}/{}{}: val R2={:.2}% (rmse={:.3}) quant R2={:.2}% (rmse={:.3}) best={:.2}% ({:.1}s)",
                    ep + 1, epochs, if is_qat { " [QAT]" } else { "" }, 100. * r2_va, rmse_va, 100. * r2_q, rmse_q, 100. * best_q_r2, t0.elapsed().as_secs_f64());
            }
        }
    }

    println!("FINAL BEST Quantized val R2 = {:.2}% (rmse = {:.4}, weight bytes = {})", 100. * best_q_r2, best_q_rmse, best_bytes.len());
    let s = String::from_utf8(best_bytes).unwrap();
    let meta = format!("SCALES=[{:.7},{:.7},{:.7},{:.7},{:.7},{:.7},{:.7}]\nBYTES={}\n",
        best_scales[0], best_scales[1], best_scales[2], best_scales[3], best_scales[4], best_scales[5], best_scales[6], s);
    std::fs::write(out_path, meta).unwrap();
    println!("Wrote quantized weights to {}", out_path);
}
