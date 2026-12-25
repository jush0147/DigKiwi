//! Distill small.bin+dense.bin into compact printable-ASCII int8 MLPs for Open League (<4KB / <16KB).
//! Usage: cargo run --release -p blockfish --features exit-study --example train_open -- NET H1 H2 OUT_PATH [EPOCHS] [LOCKS_PER_THREAD]
use blockfish::ai::exit::{arena::{Lessons, View}, Net};
use std::cell::RefCell;
use std::time::Instant;

const D: usize = 128;

#[inline]
fn rev10(x: u16) -> u16 {
    x.reverse_bits() >> 6
}

#[inline]
fn mirror_piece(p: usize) -> usize {
    match p { 3 => 4, 4 => 3, 5 => 6, 6 => 5, x => x }
}

/// Extract 128-dim canonical (L/R mirrored so hole(0) <= 4) feature vector from official `View`.
pub fn extract_view(v: &View) -> [f32; D] {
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
    if flip {
        for c in &mut hcol {
            if *c < 10 { *c = 9 - *c; }
        }
    }
    let hold = if flip { mirror_piece(v.hold) } else { v.hold };
    let mut fbag = 0u8;
    for p in 0..7 {
        if v.may_come(p) {
            fbag |= 1 << (if flip { mirror_piece(p) } else { p });
        }
    }

    let mut x = [0.0f32; D];
    for y in 0..6 {
        let mut bits = r[y];
        while bits != 0 {
            let c = bits.trailing_zeros() as usize;
            bits &= bits - 1;
            x[y * 10 + c] = 1.0;
        }
    }
    x[60 + if hcol[0] < 5 { hcol[0] } else { 5 }] = 1.0;
    for i in 1..4 {
        x[66 + (i - 1) * 11 + hcol[i]] = 1.0;
    }
    x[99 + hold] = 1.0;
    for p in 0..7 {
        if fbag >> p & 1 != 0 { x[106 + p] = 1.0; }
    }

    // 15 continuous physics features at 113..128
    let mut above = [0u16; 7];
    for y in (0..6).rev() { above[y] = above[y + 1] | r[y]; }
    let (mut cav_rows, mut cav_total, mut cav_below, mut cover_blocks, mut cav_work, mut row_trans) = (0u32, 0u32, 0u16, 0u32, 0u32, 0u32);
    for y in 0..6 {
        let cav = !r[y] & 1023 & above[y + 1];
        if cav != 0 { cav_rows += 1; cav_total += cav.count_ones(); }
        let blk = r[y] & cav_below;
        if blk != 0 { cover_blocks += blk.count_ones(); cav_work += 10 - r[y].count_ones(); }
        cav_below |= cav;
        let w = (r[y] << 1) | 1 | (1 << 11);
        row_trans += ((w ^ (w >> 1)) & 0x7ff).count_ones();
    }
    let pinholes: u32 = (0..3).map(|y| (!r[y] & 1023 & ((r[y] << 1) | 1) & ((r[y] >> 1) | 512)).count_ones()).sum();
    let mut h = [0usize; 10];
    for c in 0..10 {
        for y in (0..6).rev() {
            if r[y] >> c & 1 != 0 { h[c] = y + 1; break; }
        }
    }
    let max_h = *h.iter().max().unwrap();
    let wells_3 = (0..10).filter(|&c| {
        let l = if c > 0 { h[c - 1] } else { 6 };
        let ri = if c < 9 { h[c + 1] } else { 6 };
        l.min(ri).saturating_sub(h[c]) >= 3
    }).count();
    let work = |i: usize| -> f32 {
        let c = hcol[i];
        if c >= 10 { return 0.; }
        (0..6).filter(|&y| r[y] >> c & 1 != 0).map(|y| 10 - r[y].count_ones()).sum::<u32>() as f32
    };
    let dep0 = if hcol[0] < 10 {
        let c = hcol[0];
        (0..6).filter(|&y| r[y] >> c & 1 != 0).map(|y| (!r[y] & 1023 & above[y + 1]).count_ones()).sum::<u32>() as f32
    } else { 0. };
    let plug0 = (hcol[0] >= 10 || (r[0] >> hcol[0] & 1 != 0)) as u8 as f32;
    let plug1 = (hcol[1] >= 10 || (r[0] >> hcol[1] & 1 != 0)) as u8 as f32;

    x[113] = v.cells() as f32 / 30.0;
    x[114] = cav_total as f32 / 10.0;
    x[115] = cover_blocks as f32 / 10.0;
    x[116] = cav_rows as f32 / 6.0;
    x[117] = cav_work as f32 / 30.0;
    x[118] = row_trans as f32 / 30.0;
    x[119] = pinholes as f32 / 6.0;
    x[120] = work(0) / 20.0;
    x[121] = work(1) / 20.0;
    x[122] = work(2) / 20.0;
    x[123] = plug0;
    x[124] = plug1;
    x[125] = max_h as f32 / 6.0;
    x[126] = wells_3 as f32 / 3.0;
    x[127] = dep0 / 5.0;
    x
}

thread_local! {
    static BUF: RefCell<Vec<[f32; D]>> = const { RefCell::new(Vec::new()) };
}

fn collect_cb(v: &View) -> f32 {
    let x = extract_view(v);
    BUF.with(|b| b.borrow_mut().push(x));
    0.0
}

struct Sample {
    x: [f32; D],
    y: f32,
    w: f32,
}

fn collect(net: &Net, seed: u64, locks: usize) -> Vec<Sample> {
    let l = Lessons::new(net, seed, locks);
    BUF.with(|b| b.borrow_mut().clear());
    let _ = l.ask(collect_cb);
    let xs = BUF.with(|b| std::mem::take(&mut *b.borrow_mut()));
    xs.into_iter().zip(&l.said).filter(|(_, s)| s[1] >= 1e-3).map(|(x, s)| Sample { x, y: s[0] as f32, w: s[1] as f32 }).collect()
}

/// Printable ASCII alphabet of 91 chars: 35..=126 excluding '\\' (92).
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
                b3: 4.4,
            }
        } else {
            let s2 = (1.0 / h1 as f32).sqrt();
            Self {
                h1, h2: 0, w1, b1,
                w2: (0..h1).map(|_| randn() * s2).collect(),
                b2: vec![4.4],
                w3: vec![],
                b3: 0.0,
            }
        }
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

    fn eval_r2(&self, data: &[Sample]) -> f64 {
        let mut a1 = vec![0.0f32; self.h1];
        let mut a2 = vec![0.0f32; self.h2.max(1)];
        let wsum: f64 = data.iter().map(|s| s.w as f64).sum();
        let mean_y: f64 = data.iter().map(|s| s.w as f64 * s.y as f64).sum::<f64>() / wsum;
        let (mut num, mut den) = (0.0f64, 0.0f64);
        for s in data {
            let p = self.forward(&s.x, &mut a1, &mut a2) as f64;
            let e = s.y as f64 - p;
            num += s.w as f64 * e * e;
            let d = s.y as f64 - mean_y;
            den += s.w as f64 * d * d;
        }
        1.0 - num / den
    }
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let net_path = &args[0];
    let h1: usize = args[1].parse().unwrap();
    let h2: usize = args[2].parse().unwrap();
    let out_path = &args[3];
    let epochs: usize = args.get(4).map_or(30, |s| s.parse().unwrap());
    let locks_per_thread: usize = args.get(5).map_or(3000, |s| s.parse().unwrap());

    let t0 = Instant::now();
    let net = &Net::open(net_path);
    println!("Collecting data ({} locks x 4 train threads + 1500 val)...", locks_per_thread);
    let (train, val): (Vec<Sample>, Vec<Sample>) = std::thread::scope(|s| {
        let ths: Vec<_> = (0..4u64).map(|k| s.spawn(move || collect(net, 101 + k, locks_per_thread))).collect();
        let vh = s.spawn(move || collect(net, 201, 1500));
        let mut tr = Vec::new();
        for h in ths { tr.extend(h.join().unwrap()); }
        (tr, vh.join().unwrap())
    });
    let use_d: usize = args.get(6).map_or(D, |s| s.parse().unwrap());
    let mut train = train;
    let mut val = val;
    if use_d < D {
        for s in &mut train { for i in use_d..D { s.x[i] = 0.0; } }
        for s in &mut val { for i in use_d..D { s.x[i] = 0.0; } }
    }

    let mut m = Mlp::new(h1, h2, 42);
    let n_params = m.w1.len() + m.b1.len() + m.w2.len() + m.b2.len() + m.w3.len() + if h2 > 0 { 1 } else { 0 };
    println!("Model: {} -> {} -> {} -> 1 ({} params)", D, h1, h2, n_params);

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

    for ep in 0..epochs {
        for i in (1..idx.len()).rev() {
            rng ^= rng << 13; rng ^= rng >> 7; rng ^= rng << 17;
            let j = (rng as usize) % (i + 1);
            idx.swap(i, j);
        }
        let lr = 0.004 * 0.5 * (1.0 + (std::f32::consts::PI * ep as f32 / epochs as f32).cos()) + 0.00015;
        for chunk in idx.chunks(bs) {
            step += 1;
            let sub = (chunk.len() + 3) / 4;
            let partials: Vec<(Vec<f32>, Vec<f32>, Vec<f32>, Vec<f32>, Vec<f32>, f32, f32)> = std::thread::scope(|sc| {
                let m_ref = &m;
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
                        let pred = m_ref.forward(&s.x, &mut a1, &mut a2);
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
        if (ep + 1) % 5 == 0 || ep + 1 == epochs {
            let r2_tr = m.eval_r2(&train[..train.len().min(30000)]);
            let r2_va = m.eval_r2(&val);
            println!("ep {:2}/{}: train R2={:.2}% val R2={:.2}% ({:.1}s)", ep + 1, epochs, 100. * r2_tr, 100. * r2_va, t0.elapsed().as_secs_f64());
        }
    }

    let (sw1, bw1, mut qw1) = quantize_slice(&m.w1[..use_d * h1]);
    qw1.resize(D * h1, 0.0);
    let (sb1, bb1, qb1) = quantize_slice(&m.b1);
    let (sw2, bw2, qw2) = quantize_slice(&m.w2);
    let (sb2, bb2, qb2) = quantize_slice(&m.b2);
    let (sw3, bw3, qw3) = if h2 > 0 { quantize_slice(&m.w3) } else { (1.0, vec![], vec![]) };
    let qm = Mlp { h1, h2, w1: qw1, b1: qb1, w2: qw2, b2: qb2, w3: qw3, b3: m.b3 };
    let r2_q = qm.eval_r2(&val);
    println!("Quantized val R2 = {:.2}% (total weight bytes = {})", 100. * r2_q, bw1.len() + bb1.len() + bw2.len() + bb2.len() + bw3.len());

    let mut all_bytes = Vec::new();
    all_bytes.extend(&bw1);
    all_bytes.extend(&bb1);
    all_bytes.extend(&bw2);
    all_bytes.extend(&bb2);
    all_bytes.extend(&bw3);
    let s = String::from_utf8(all_bytes).unwrap();
    let meta = format!("SCALES=[{:.7},{:.7},{:.7},{:.7},{:.7},{:.7}]\nBYTES={}\n", sw1, sb1, sw2, sb2, sw3, m.b3, s);
    std::fs::write(out_path, meta).unwrap();
    println!("Wrote quantized weights to {}", out_path);
}
