//! Pure-Rust multi-threaded AdamW trainer for 10-Column Spatial Equivariant ColNet (`COL4` / `COL8`).
//! Zero external ML dependencies; exports binary weights directly readable by `flux/colnet.rs`.
//!
//! Usage:
//!   train_colnet --gradcheck
//!   train_colnet <data.bin> <arm: col4|col8> <out.bin> [passes=8] [batch=256] [lr=2e-3] [threads=4]
use blockfish::ai::gen8h::Rec8H;
use std::{env, fs, time::Instant};

const C: usize = 64;
const B: usize = 4;
const HH: usize = 64;
const SWAP: [usize; 7] = [0, 1, 2, 4, 3, 6, 5];

#[derive(Clone)]
struct Params {
    h_count: usize,
    col_lut: Vec<f32>,     // [64 * C]
    pos_emb: Vec<f32>,     // [10 * C]
    hole_emb: Vec<f32>,    // [h_count * C]
    hole_unseen: Vec<f32>, // [h_count * C]
    hand_emb: Vec<f32>,    // [7 * C]
    bag_emb: Vec<f32>,     // [7 * C]
    dw_w: Vec<Vec<f32>>,   // B x [5 * C]
    dw_b: Vec<Vec<f32>>,   // B x [C]
    pw_w: Vec<Vec<f32>>,   // B x [C * C] layout [in][out]
    pw_b: Vec<Vec<f32>>,   // B x [C]
    head1_w: Vec<f32>,     // [4 * C * HH] layout [in][out]
    head1_b: Vec<f32>,     // [HH]
    head2_w: Vec<f32>,     // [HH]
    head2_b: f32,
}

impl Params {
    fn zeros(h_count: usize) -> Self {
        Self {
            h_count,
            col_lut: vec![0.0; 64 * C],
            pos_emb: vec![0.0; 10 * C],
            hole_emb: vec![0.0; h_count * C],
            hole_unseen: vec![0.0; h_count * C],
            hand_emb: vec![0.0; 7 * C],
            bag_emb: vec![0.0; 7 * C],
            dw_w: (0..B).map(|_| vec![0.0; 5 * C]).collect(),
            dw_b: (0..B).map(|_| vec![0.0; C]).collect(),
            pw_w: (0..B).map(|_| vec![0.0; C * C]).collect(),
            pw_b: (0..B).map(|_| vec![0.0; C]).collect(),
            head1_w: vec![0.0; 4 * C * HH],
            head1_b: vec![0.0; HH],
            head2_w: vec![0.0; HH],
            head2_b: 0.0,
        }
    }

    fn init_random(h_count: usize, seed: u64) -> Self {
        let mut rng = seed | 1;
        let mut rand_f = |scale: f32| -> f32 {
            rng ^= rng << 13;
            rng ^= rng >> 7;
            rng ^= rng << 17;
            let u = ((rng >> 11) as f64) * (1.0 / ((1u64 << 53) as f64));
            ((u * 2.0 - 1.0) as f32) * scale
        };
        let mut p = Self::zeros(h_count);
        let fill = |v: &mut [f32], s: f32, rf: &mut dyn FnMut(f32) -> f32| {
            for x in v.iter_mut() {
                *x = rf(s);
            }
        };
        fill(&mut p.col_lut, 0.08, &mut rand_f);
        fill(&mut p.pos_emb, 0.04, &mut rand_f);
        fill(&mut p.hole_emb, 0.08, &mut rand_f);
        fill(&mut p.hole_unseen, 0.04, &mut rand_f);
        fill(&mut p.hand_emb, 0.05, &mut rand_f);
        fill(&mut p.bag_emb, 0.05, &mut rand_f);
        for b in 0..B {
            fill(&mut p.dw_w[b], (1.0 / 5.0f32).sqrt(), &mut rand_f);
            fill(&mut p.pw_w[b], (2.0 / C as f32).sqrt() * 0.5, &mut rand_f);
        }
        fill(&mut p.head1_w, (2.0 / (4 * C) as f32).sqrt(), &mut rand_f);
        // Zero-init head2 so initial predictions start near 0 (residual over flux+leaf)
        p
    }

    fn zero_out(&mut self) {
        self.col_lut.fill(0.0);
        self.pos_emb.fill(0.0);
        self.hole_emb.fill(0.0);
        self.hole_unseen.fill(0.0);
        self.hand_emb.fill(0.0);
        self.bag_emb.fill(0.0);
        for b in 0..B {
            self.dw_w[b].fill(0.0);
            self.dw_b[b].fill(0.0);
            self.pw_w[b].fill(0.0);
            self.pw_b[b].fill(0.0);
        }
        self.head1_w.fill(0.0);
        self.head1_b.fill(0.0);
        self.head2_w.fill(0.0);
        self.head2_b = 0.0;
    }

    fn add_assign(&mut self, other: &Self) {
        let add = |a: &mut [f32], b: &[f32]| {
            for (x, &y) in a.iter_mut().zip(b) {
                *x += y;
            }
        };
        add(&mut self.col_lut, &other.col_lut);
        add(&mut self.pos_emb, &other.pos_emb);
        add(&mut self.hole_emb, &other.hole_emb);
        add(&mut self.hole_unseen, &other.hole_unseen);
        add(&mut self.hand_emb, &other.hand_emb);
        add(&mut self.bag_emb, &other.bag_emb);
        for b in 0..B {
            add(&mut self.dw_w[b], &other.dw_w[b]);
            add(&mut self.dw_b[b], &other.dw_b[b]);
            add(&mut self.pw_w[b], &other.pw_w[b]);
            add(&mut self.pw_b[b], &other.pw_b[b]);
        }
        add(&mut self.head1_w, &other.head1_w);
        add(&mut self.head1_b, &other.head1_b);
        add(&mut self.head2_w, &other.head2_w);
        self.head2_b += other.head2_b;
    }

    fn as_slices_mut(&mut self) -> Vec<&mut [f32]> {
        let mut v: Vec<&mut [f32]> = vec![
            &mut self.col_lut,
            &mut self.pos_emb,
            &mut self.hole_emb,
            &mut self.hole_unseen,
            &mut self.hand_emb,
            &mut self.bag_emb,
        ];
        for (((dw_w, dw_b), pw_w), pw_b) in self
            .dw_w
            .iter_mut()
            .zip(self.dw_b.iter_mut())
            .zip(self.pw_w.iter_mut())
            .zip(self.pw_b.iter_mut())
        {
            v.push(dw_w);
            v.push(dw_b);
            v.push(pw_w);
            v.push(pw_b);
        }
        v.push(&mut self.head1_w);
        v.push(&mut self.head1_b);
        v.push(&mut self.head2_w);
        v.push(std::slice::from_mut(&mut self.head2_b));
        v
    }

    fn as_slices(&self) -> Vec<&[f32]> {
        let mut v: Vec<&[f32]> = vec![
            &self.col_lut,
            &self.pos_emb,
            &self.hole_emb,
            &self.hole_unseen,
            &self.hand_emb,
            &self.bag_emb,
        ];
        for b in 0..B {
            v.push(&self.dw_w[b]);
            v.push(&self.dw_b[b]);
            v.push(&self.pw_w[b]);
            v.push(&self.pw_b[b]);
        }
        v.push(&self.head1_w);
        v.push(&self.head1_b);
        v.push(&self.head2_w);
        v.push(std::slice::from_ref(&self.head2_b));
        v
    }

    fn export_bin(&self, path: &str) {
        let mut bytes = Vec::new();
        bytes.extend_from_slice(if self.h_count == 8 { b"COL8" } else { b"COL4" });
        bytes.extend_from_slice(&(C as u32).to_le_bytes());
        bytes.extend_from_slice(&(B as u32).to_le_bytes());
        bytes.extend_from_slice(&(HH as u32).to_le_bytes());
        for sl in self.as_slices() {
            for &f in sl {
                bytes.extend_from_slice(&f.to_le_bytes());
            }
        }
        fs::write(path, &bytes).expect("write colnet bin");
    }
}

struct Act {
    pats: [usize; 10],
    hcols: [usize; 8],
    hand: usize,
    bag: u8,
    h_in: [[f32; 10 * C]; B + 1], // h_in[0] = post-ReLU stem; h_in[b+1] = post-ReLU block b
    u_mid: [[f32; 10 * C]; B],    // post-ReLU dw5
    max_idx: [usize; C],
    pool: [f32; 4 * C],
    h1: [f32; HH], // post-ReLU head1
}

impl Default for Act {
    fn default() -> Self {
        Self {
            pats: [0; 10],
            hcols: [10; 8],
            hand: 0,
            bag: 0,
            h_in: [[0.0; 10 * C]; B + 1],
            u_mid: [[0.0; 10 * C]; B],
            max_idx: [0; C],
            pool: [0.0; 4 * C],
            h1: [0.0; HH],
        }
    }
}

#[inline]
fn decode_sample(r: &Rec8H, h_count: usize, flip: bool) -> ([usize; 10], [usize; 8], usize, u8) {
    let mut pats = [0usize; 10];
    let cap = r.cap;
    for x in 0..10 {
        let sx = if flip { 9 - x } else { x };
        pats[x] = (((cap >> sx) & 1)
            | (((cap >> (10 + sx)) & 1) << 1)
            | (((cap >> (20 + sx)) & 1) << 2)
            | (((cap >> (30 + sx)) & 1) << 3)
            | (((cap >> (40 + sx)) & 1) << 4)
            | (((cap >> (50 + sx)) & 1) << 5)) as usize;
    }
    let mut hcols = [10usize; 8];
    for i in 0..h_count {
        let c = ((r.holes >> (4 * i)) & 15) as usize;
        hcols[i] = if c < 10 {
            if flip { 9 - c } else { c }
        } else {
            10
        };
    }
    let mut hand = (r.hand as usize).min(6);
    let mut bag = r.bag & 127;
    if flip {
        hand = SWAP[hand];
        let mut nb = 0u8;
        for p in 0..7 {
            if (bag >> p) & 1 != 0 {
                nb |= 1 << SWAP[p];
            }
        }
        bag = nb;
    }
    (pats, hcols, hand, bag)
}

fn forward(p: &Params, r: &Rec8H, flip: bool, act: &mut Act) -> f32 {
    let (pats, hcols, hand, bag) = decode_sample(r, p.h_count, flip);
    act.pats = pats;
    act.hcols = hcols;
    act.hand = hand;
    act.bag = bag;

    let mut glob = [0.0f32; C];
    let hs = &p.hand_emb[hand * C..(hand + 1) * C];
    glob.copy_from_slice(hs);
    for bit in 0..7 {
        if (bag >> bit) & 1 != 0 {
            let bs = &p.bag_emb[bit * C..(bit + 1) * C];
            for j in 0..C {
                glob[j] += bs[j];
            }
        }
    }
    for i in 0..p.h_count {
        if hcols[i] >= 10 {
            let us = &p.hole_unseen[i * C..(i + 1) * C];
            for j in 0..C {
                glob[j] += us[j];
            }
        }
    }

    let h0 = &mut act.h_in[0];
    for x in 0..10 {
        let lut = &p.col_lut[pats[x] * C..];
        let pos = &p.pos_emb[x * C..];
        let dst = &mut h0[x * C..(x + 1) * C];
        for j in 0..C {
            dst[j] = lut[j] + pos[j] + glob[j];
        }
    }
    for i in 0..p.h_count {
        let col = hcols[i];
        if col < 10 {
            let he = &p.hole_emb[i * C..];
            let dst = &mut h0[col * C..(col + 1) * C];
            for j in 0..C {
                dst[j] += he[j];
            }
        }
    }
    for v in h0.iter_mut() {
        if *v < 0.0 {
            *v = 0.0;
        }
    }

    for b in 0..B {
        let (left, right) = act.h_in.split_at_mut(b + 1);
        let h_prev = &left[b];
        let h_next = &mut right[0];
        let u = &mut act.u_mid[b];
        let dw_w = &p.dw_w[b];
        let dw_b = &p.dw_b[b];
        let pw_w = &p.pw_w[b];
        let pw_b = &p.pw_b[b];

        for x in 0..10 {
            let dst = &mut u[x * C..(x + 1) * C];
            dst.copy_from_slice(dw_b);
            for tap in 0..5usize {
                let sx = x as isize + tap as isize - 2;
                if (0..10).contains(&sx) {
                    let src = &h_prev[(sx as usize) * C..];
                    let w = &dw_w[tap * C..];
                    for j in 0..C {
                        dst[j] += src[j] * w[j];
                    }
                }
            }
            for v in dst.iter_mut() {
                if *v < 0.0 {
                    *v = 0.0;
                }
            }
        }

        for x in 0..10 {
            let src = &u[x * C..(x + 1) * C];
            let dst = &mut h_next[x * C..(x + 1) * C];
            let hp = &h_prev[x * C..(x + 1) * C];
            for j in 0..C {
                dst[j] = hp[j] + pw_b[j];
            }
            for ic in 0..C {
                let a = src[ic];
                if a != 0.0 {
                    let w = &pw_w[ic * C..];
                    for j in 0..C {
                        dst[j] += a * w[j];
                    }
                }
            }
            for v in dst.iter_mut() {
                if *v < 0.0 {
                    *v = 0.0;
                }
            }
        }
    }

    let h_last = &act.h_in[B];
    for j in 0..C {
        let mut sum = 0.0f32;
        let mut mx = f32::NEG_INFINITY;
        let mut mx_x = 0usize;
        for x in 0..10 {
            let v = h_last[x * C + j];
            sum += v;
            if v > mx {
                mx = v;
                mx_x = x;
            }
        }
        act.pool[j] = sum * 0.1;
        act.pool[C + j] = mx;
        act.max_idx[j] = mx_x;
    }
    if hcols[0] < 10 {
        act.pool[2 * C..3 * C].copy_from_slice(&h_last[hcols[0] * C..(hcols[0] + 1) * C]);
    } else {
        act.pool[2 * C..3 * C].fill(0.0);
    }
    if hcols[1] < 10 {
        act.pool[3 * C..4 * C].copy_from_slice(&h_last[hcols[1] * C..(hcols[1] + 1) * C]);
    } else {
        act.pool[3 * C..4 * C].fill(0.0);
    }

    act.h1.copy_from_slice(&p.head1_b);
    for ic in 0..(4 * C) {
        let a = act.pool[ic];
        if a != 0.0 {
            let w = &p.head1_w[ic * HH..];
            for j in 0..HH {
                act.h1[j] += a * w[j];
            }
        }
    }
    let mut out = p.head2_b;
    for j in 0..HH {
        if act.h1[j] > 0.0 {
            out += act.h1[j] * p.head2_w[j];
        } else {
            act.h1[j] = 0.0;
        }
    }
    out
}

fn backward(p: &Params, act: &Act, d_out: f32, g: &mut Params) {
    // Head 2
    g.head2_b += d_out;
    let mut d_h1 = [0.0f32; HH];
    for j in 0..HH {
        if act.h1[j] > 0.0 {
            g.head2_w[j] += d_out * act.h1[j];
            d_h1[j] = d_out * p.head2_w[j];
        }
    }
    // Head 1
    for j in 0..HH {
        g.head1_b[j] += d_h1[j];
    }
    let mut d_pool = [0.0f32; 4 * C];
    for ic in 0..(4 * C) {
        let a = act.pool[ic];
        let pw = &p.head1_w[ic * HH..];
        let gw = &mut g.head1_w[ic * HH..];
        let mut dp = 0.0f32;
        if a != 0.0 {
            for j in 0..HH {
                gw[j] += a * d_h1[j];
                dp += pw[j] * d_h1[j];
            }
        } else {
            for j in 0..HH {
                dp += pw[j] * d_h1[j];
            }
        }
        d_pool[ic] = dp;
    }

    // Readout -> d_h [10 * C]
    let mut d_h = [0.0f32; 10 * C];
    for x in 0..10 {
        for j in 0..C {
            d_h[x * C + j] += d_pool[j] * 0.1;
        }
    }
    for j in 0..C {
        d_h[act.max_idx[j] * C + j] += d_pool[C + j];
    }
    if act.hcols[0] < 10 {
        let off = act.hcols[0] * C;
        for j in 0..C {
            d_h[off + j] += d_pool[2 * C + j];
        }
    }
    if act.hcols[1] < 10 {
        let off = act.hcols[1] * C;
        for j in 0..C {
            d_h[off + j] += d_pool[3 * C + j];
        }
    }

    // Residual blocks backward
    let mut d_u = [0.0f32; 10 * C];
    let mut d_h_prev = [0.0f32; 10 * C];
    for b in (0..B).rev() {
        let h_next = &act.h_in[b + 1];
        let h_prev = &act.h_in[b];
        let u = &act.u_mid[b];
        let pw_w = &p.pw_w[b];
        let dw_w = &p.dw_w[b];
        let g_pw_w = &mut g.pw_w[b];
        let g_pw_b = &mut g.pw_b[b];
        let g_dw_w = &mut g.dw_w[b];
        let g_dw_b = &mut g.dw_b[b];

        // Mask by post-ReLU h_next > 0
        for i in 0..(10 * C) {
            if h_next[i] <= 0.0 {
                d_h[i] = 0.0;
            }
        }
        // Residual skip carries d_h directly to d_h_prev
        d_h_prev.copy_from_slice(&d_h);

        // Pointwise backward
        d_u.fill(0.0);
        for x in 0..10 {
            let dhx = &d_h[x * C..(x + 1) * C];
            let ux = &u[x * C..(x + 1) * C];
            let dux = &mut d_u[x * C..(x + 1) * C];
            for j in 0..C {
                g_pw_b[j] += dhx[j];
            }
            for ic in 0..C {
                let a = ux[ic];
                if a > 0.0 {
                    let w = &pw_w[ic * C..];
                    let gw = &mut g_pw_w[ic * C..];
                    let mut acc = 0.0f32;
                    for j in 0..C {
                        gw[j] += a * dhx[j];
                        acc += w[j] * dhx[j];
                    }
                    dux[ic] = acc;
                }
            }
        }

        // Depthwise k=5 backward (u > 0 already enforced above by dux[ic] = 0 when a == 0)
        for x in 0..10 {
            let dux = &d_u[x * C..(x + 1) * C];
            for j in 0..C {
                g_dw_b[j] += dux[j];
            }
            for tap in 0..5usize {
                let sx = x as isize + tap as isize - 2;
                if (0..10).contains(&sx) {
                    let s_off = (sx as usize) * C;
                    let src = &h_prev[s_off..];
                    let dhp = &mut d_h_prev[s_off..];
                    let w = &dw_w[tap * C..];
                    let gw = &mut g_dw_w[tap * C..];
                    for j in 0..C {
                        gw[j] += src[j] * dux[j];
                        dhp[j] += w[j] * dux[j];
                    }
                }
            }
        }
        d_h.copy_from_slice(&d_h_prev);
    }

    // Stem backward (mask by h_in[0] > 0)
    let h0 = &act.h_in[0];
    let mut d_glob = [0.0f32; C];
    for x in 0..10 {
        let off = x * C;
        let lut_off = act.pats[x] * C;
        for j in 0..C {
            if h0[off + j] > 0.0 {
                let v = d_h[off + j];
                g.col_lut[lut_off + j] += v;
                g.pos_emb[off + j] += v;
                d_glob[j] += v;
            }
        }
    }
    for i in 0..p.h_count {
        let col = act.hcols[i];
        if col < 10 {
            let off = col * C;
            let he = &mut g.hole_emb[i * C..];
            for j in 0..C {
                if h0[off + j] > 0.0 {
                    he[j] += d_h[off + j];
                }
            }
        } else {
            let ue = &mut g.hole_unseen[i * C..];
            for j in 0..C {
                ue[j] += d_glob[j];
            }
        }
    }
    let gh = &mut g.hand_emb[act.hand * C..];
    for j in 0..C {
        gh[j] += d_glob[j];
    }
    for bit in 0..7 {
        if (act.bag >> bit) & 1 != 0 {
            let gb = &mut g.bag_emb[bit * C..];
            for j in 0..C {
                gb[j] += d_glob[j];
            }
        }
    }
}

fn run_gradcheck() {
    let mut p = Params::init_random(8, 777);
    // Give head2_w non-zero weights for gradcheck
    for (i, w) in p.head2_w.iter_mut().enumerate() {
        *w = ((i as f32) * 0.03 - 0.9) * 0.1;
    }
    let rec = Rec8H {
        cap: 0x0015_2a3f_1234_5678 & ((1u64 << 60) - 1),
        holes: 0x8450_9273,
        hand: 3,
        bag: 0b1010110,
        dug: 1,
        reset: 0,
        base_val: 0.0,
        net_val: 0.0,
    };
    let mut act = Act::default();
    let mut g = Params::zeros(8);
    let y0 = forward(&p, &rec, false, &mut act);
    backward(&p, &act, 1.0, &mut g);

    let eps = 1e-4f32;
    let mut max_rel = 0.0f32;
    let mut checked = 0usize;
    let n_slices = p.as_slices().len();
    for si in 0..n_slices {
        let len = p.as_slices()[si].len();
        let step = (len / 7).max(1);
        for idx in (0..len).step_by(step) {
            let ana = g.as_slices()[si][idx];
            let orig = p.as_slices()[si][idx];
            p.as_slices_mut()[si][idx] = orig + eps;
            let yp = forward(&p, &rec, false, &mut act);
            p.as_slices_mut()[si][idx] = orig - eps;
            let ym = forward(&p, &rec, false, &mut act);
            p.as_slices_mut()[si][idx] = orig;
            let num = (yp - ym) / (2.0 * eps);
            let denom = ana.abs().max(num.abs()).max(1e-3);
            let rel = (ana - num).abs() / denom;
            if rel > 0.02 {
                println!("  WARN tensor={} idx={} ana={:.6} num={:.6} rel={:.4}", si, idx, ana, num, rel);
            }
            if rel > max_rel {
                max_rel = rel;
            }
            checked += 1;
        }
    }
    println!(
        "GRADCHECK y0={:.6}, checked={} params across {} tensors, max_rel_err={:.6}",
        y0, checked, n_slices, max_rel
    );
    assert!(max_rel < 2e-2, "gradcheck failed: max_rel={}", max_rel);
}

fn compute_td_targets(recs: &[Rec8H], lam: f64) -> (Vec<f32>, Vec<bool>, f64) {
    let n = recs.len();
    let mut dug_sum = 0.0f64;
    let mut valid_cnt = 0usize;
    for t in 0..n - 1 {
        if recs[t].reset == 0 {
            dug_sum += recs[t + 1].dug as f64;
            valid_cnt += 1;
        }
    }
    let pace = dug_sum / valid_cnt as f64;
    let mut adv = vec![0.0f64; n];
    let mut running = 0.0f64;
    for t in (0..n - 1).rev() {
        if recs[t].reset != 0 {
            running = 0.0;
        } else {
            let v0 = recs[t].base_val as f64 + recs[t].net_val as f64;
            let v1 = recs[t + 1].base_val as f64 + recs[t + 1].net_val as f64;
            let delta = (pace - recs[t + 1].dug as f64) + v1 - v0;
            running = delta + lam * running;
            adv[t] = running;
        }
    }
    let mut keep = vec![true; n];
    keep[n - 1] = false;
    for t in (0..n).rev() {
        if recs[t].reset != 0 {
            let lo = t.saturating_sub(12);
            for k in lo..=t {
                keep[k] = false;
            }
        }
    }
    let y: Vec<f32> = (0..n).map(|t| (recs[t].net_val as f64 + adv[t]) as f32).collect();
    (y, keep, pace)
}

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.iter().any(|a| a == "--gradcheck") {
        run_gradcheck();
        return;
    }
    if args.len() < 4 {
        eprintln!("Usage: {} <data.bin> <col4|col8> <out.bin> [passes=8] [batch=512] [lr=2e-3] [threads=4]", args[0]);
        std::process::exit(1);
    }
    let data_path = &args[1];
    let arm = args[2].as_str();
    let out_path = &args[3];
    let passes: f64 = args.get(4).and_then(|s| s.parse().ok()).unwrap_or(8.0);
    let batch: usize = args.get(5).and_then(|s| s.parse().ok()).unwrap_or(512);
    let lr0: f32 = args.get(6).and_then(|s| s.parse().ok()).unwrap_or(2e-3);
    let threads: usize = args.get(7).and_then(|s| s.parse().ok()).unwrap_or(4);
    let (h_count, residual_mode) = match arm {
        "col4" => (4usize, false),
        "col8" => (8usize, false),
        "col4_res" => (4usize, true),
        "col8_res" => (8usize, true),
        _ => panic!("arm must be col4, col8, col4_res, or col8_res"),
    };

    let raw = fs::read(data_path).expect("read data.bin");
    let rec_sz = std::mem::size_of::<Rec8H>();
    assert_eq!(rec_sz, 24);
    assert_eq!(raw.len() % rec_sz, 0);
    let n = raw.len() / rec_sz;
    let mut recs: Vec<Rec8H> = Vec::with_capacity(n);
    unsafe {
        std::ptr::copy_nonoverlapping(raw.as_ptr(), recs.as_mut_ptr() as *mut u8, raw.len());
        recs.set_len(n);
    }
    drop(raw);

    let (mut y, keep, pace) = compute_td_targets(&recs, 0.7);
    if residual_mode {
        for t in 0..n {
            y[t] -= recs[t].net_val;
        }
    }
    let cut = (n * 95) / 100;
    let tr_idx: Vec<usize> = (0..cut).filter(|&i| keep[i]).collect();
    let te_idx: Vec<usize> = (cut..n).filter(|&i| keep[i]).collect();

    let shipped_mse: f64 = te_idx
        .iter()
        .map(|&i| {
            let base_pred = if residual_mode { 0.0 } else { recs[i].net_val as f64 };
            let d = base_pred - y[i] as f64;
            d * d
        })
        .sum::<f64>()
        / te_idx.len() as f64;

    println!(
        "[{}] Loaded {} recs (train={}, val={}, pace={:.5}) | shipped_net_mse={:.5}",
        arm,
        n,
        tr_idx.len(),
        te_idx.len(),
        pace,
        shipped_mse
    );

    let mut params = Params::init_random(h_count, 20261230);
    let mut ema = params.clone();
    let mut m1 = Params::zeros(h_count);
    let mut m2 = Params::zeros(h_count);

    let total_steps = ((passes * tr_idx.len() as f64) / batch as f64).round() as usize;
    let mut rng = 0xdead_beef_cafe_1234u64;
    let t0 = Instant::now();
    let mut loss_ema = 0.0f64;

    let eval_val = |ep: &Params| -> (f64, f64) {
        let cap_n = te_idx.len().min(60_000);
        let chunk = (cap_n + threads - 1) / threads;
        let parts: Vec<(f64, f64, usize)> = std::thread::scope(|s| {
            let mut hs = Vec::new();
            for tid in 0..threads {
                let lo = tid * chunk;
                let hi = (lo + chunk).min(cap_n);
                let te_sl = &te_idx[lo..hi];
                let recs_r = &recs;
                let y_r = &y;
                hs.push(s.spawn(move || {
                    let mut act = Act::default();
                    let mut es = 0.0f64;
                    let mut em = 0.0f64;
                    for &i in te_sl {
                        let p0 = forward(ep, &recs_r[i], false, &mut act) as f64;
                        let p1 = forward(ep, &recs_r[i], true, &mut act) as f64;
                        let yt = y_r[i] as f64;
                        es += (p0 - yt) * (p0 - yt);
                        let pm = 0.5 * (p0 + p1);
                        em += (pm - yt) * (pm - yt);
                    }
                    (es, em, te_sl.len())
                }));
            }
            hs.into_iter().map(|h| h.join().unwrap()).collect()
        });
        let tot_n: usize = parts.iter().map(|x| x.2).sum();
        let es: f64 = parts.iter().map(|x| x.0).sum();
        let em: f64 = parts.iter().map(|x| x.1).sum();
        (es / tot_n as f64, em / tot_n as f64)
    };

    let mut batch_ids = vec![0usize; batch];
    let mut grad_total = Params::zeros(h_count);
    let mut t_grads: Vec<Params> = (0..threads).map(|_| Params::zeros(h_count)).collect();

    for step in 1..=total_steps {
        for slot in &mut batch_ids {
            rng ^= rng << 13;
            rng ^= rng >> 7;
            rng ^= rng << 17;
            *slot = tr_idx[(rng as usize) % tr_idx.len()];
        }
        let flip = (step & 1) == 1;
        let per = (batch + threads - 1) / threads;

        let step_loss: f64 = std::thread::scope(|s| {
            let mut hs = Vec::new();
            let p_ref = &params;
            let recs_r = &recs;
            let y_r = &y;
            let b_ref = &batch_ids;
            for (tid, tg) in t_grads.iter_mut().enumerate() {
                let lo = tid * per;
                let hi = (lo + per).min(batch);
                hs.push(s.spawn(move || {
                    tg.zero_out();
                    let mut act = Act::default();
                    let mut lsum = 0.0f64;
                    let inv_b = 2.0 / batch as f32;
                    for &idx in &b_ref[lo..hi] {
                        let pred = forward(p_ref, &recs_r[idx], flip, &mut act);
                        let err = pred - y_r[idx];
                        lsum += (err as f64) * (err as f64);
                        backward(p_ref, &act, err * inv_b, tg);
                    }
                    lsum
                }));
            }
            hs.into_iter().map(|h| h.join().unwrap()).sum::<f64>() / batch as f64
        });

        grad_total.zero_out();
        for tg in &t_grads {
            grad_total.add_assign(tg);
        }

        // AdamW + cosine LR
        let frac = step as f64 / total_steps as f64;
        let warm = (step as f64 / 300.0).min(1.0);
        let cos_m = 0.01 + 0.99 * 0.5 * (1.0 + (std::f64::consts::PI * frac).cos());
        let lr = lr0 * (warm * cos_m) as f32;
        let b1 = 0.9f32;
        let b2 = 0.999f32;
        let wd = 1e-4f32;
        let bc1 = 1.0 - b1.powi(step as i32);
        let bc2 = 1.0 - b2.powi(step as i32);
        let step_sz = lr / bc1;
        let inv_bc2 = 1.0 / bc2;
        let ema_k = (step as f32 / (step as f32 + 10.0)).min(0.998);

        let mut p_sl = params.as_slices_mut();
        let mut e_sl = ema.as_slices_mut();
        let mut m1_sl = m1.as_slices_mut();
        let mut m2_sl = m2.as_slices_mut();
        let g_sl = grad_total.as_slices();
        for si in 0..p_sl.len() {
            let ps = &mut p_sl[si];
            let es = &mut e_sl[si];
            let v1 = &mut m1_sl[si];
            let v2 = &mut m2_sl[si];
            let gs = g_sl[si];
            for i in 0..ps.len() {
                let gi = gs[i];
                v1[i] = b1 * v1[i] + (1.0 - b1) * gi;
                v2[i] = b2 * v2[i] + (1.0 - b2) * gi * gi;
                let denom = (v2[i] * inv_bc2).sqrt() + 1e-8;
                ps[i] = ps[i] * (1.0 - lr * wd) - step_sz * v1[i] / denom;
                es[i] = ema_k * es[i] + (1.0 - ema_k) * ps[i];
            }
        }

        loss_ema = if step == 1 { step_loss } else { 0.98 * loss_ema + 0.02 * step_loss };

        if step % (total_steps / 8).max(1) == 0 || step == total_steps {
            let (vs, vm) = eval_val(&ema);
            let secs = t0.elapsed().as_secs_f64();
            let bps = (step * batch) as f64 / secs;
            println!(
                "[{}] step {}/{} ({:.1}x, {:.1}s, {:.0} b/s) tr={:.5} val={:.5} mir={:.5} (vs shipped {:.5}, delta={:+.5})",
                arm, step, total_steps, frac * passes, secs, bps, loss_ema, vs, vm, shipped_mse, vs - shipped_mse
            );
        }
    }

    ema.export_bin(out_path);
    println!("[{}] Exported {}", arm, out_path);
}
