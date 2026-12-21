//! Offline pure-CPU trainer for 3 sparse Residual NNUE variants:
//! 1. `nnue_single.bin` — single-trajectory 20-step digs Huber residual baseline
//! 2. `nnue_val.bin`    — deep H=10 teacher absolute afterstate value baseline
//! 3. `nnue_pair.bin`   — Pairwise Action-Advantage Huber distillation + 0.15 * L_val anchor
//!
//! Training operates internally in **lines** (`O(1)` scale, `OUT_SCALE = 1000.0`) so AdamW
//! updates, weight decay, and `ClampedReLU [0,2]` gradients are properly conditioned.
//! Exported models scale `(w2, b2, delta_lin)` by `OUT_SCALE` back into milli-lines to match
//! `ResidualNnue::predict` and `flux.txt` exactly.

use neon_pairwise_nnue::{
    extract_features, Geom, ResidualNnue, FEAT_DIM, HIDDEN, MAX_ACTIVE,
};
use serde::Serialize;
use std::fs::{self, File};
use std::io::{BufReader, Read};
use std::time::Instant;

const OUT_SCALE: f32 = 1000.0;
const EPOCHS: usize = 20;
const LR_MAX: f32 = 2e-3;
const LR_MIN: f32 = 1e-4;
const WD: f32 = 1e-2;
const VAL_ANCHOR: f32 = 0.15;
const TRAIN_GAME_SPLIT: u16 = 64;

struct RawSample {
    game_idx: u16,
    group_id: u32,
    _hand: u8,
    dug: u8,
    is_played: u8,
    has_traj20: u8,
    _cap: u64,
    _holes: [u64; 4],
    deep_q_abs: f32,
    traj_20_digs: f32,
    flux_base: i32,
    extra: f32,
    active: [u16; MAX_ACTIVE],
    n_active: u8,
}

fn load_dataset(path: &str, geom: &Geom) -> Vec<RawSample> {
    let mut r = BufReader::new(File::open(path).unwrap());
    let mut hdr = [0u8; 16];
    r.read_exact(&mut hdr).unwrap();
    assert_eq!(&hdr[0..8], b"NNUEDAT1");
    let n_samples = u32::from_le_bytes(hdr[8..12].try_into().unwrap()) as usize;
    let _n_groups = u32::from_le_bytes(hdr[12..16].try_into().unwrap()) as usize;
    let mut samples = Vec::with_capacity(n_samples);
    let mut b2 = [0u8; 2];
    let mut b4 = [0u8; 4];
    let mut b8 = [0u8; 8];
    for _ in 0..n_samples {
        r.read_exact(&mut b2).unwrap();
        let game_idx = u16::from_le_bytes(b2);
        r.read_exact(&mut b2).unwrap();
        let _turn = u16::from_le_bytes(b2);
        r.read_exact(&mut b4).unwrap();
        let group_id = u32::from_le_bytes(b4);
        r.read_exact(&mut b4).unwrap();
        let [hand, dug, is_played, has_traj20] = b4;
        r.read_exact(&mut b8).unwrap();
        let cap = u64::from_le_bytes(b8);
        let mut holes = [0u64; 4];
        for h in &mut holes {
            r.read_exact(&mut b8).unwrap();
            *h = u64::from_le_bytes(b8);
        }
        r.read_exact(&mut b4).unwrap();
        let deep_q_abs = f32::from_le_bytes(b4);
        r.read_exact(&mut b4).unwrap();
        let traj_20_digs = f32::from_le_bytes(b4);
        let mut active = [0u16; MAX_ACTIVE];
        let (flux_base, n_act) = extract_features(cap, hand, &holes, &geom.weights, &mut active);
        let extra = (50 * (cap >> 30).count_ones() + 5 * cap.count_ones()) as f32;
        samples.push(RawSample {
            game_idx,
            group_id,
            _hand: hand,
            dug,
            is_played,
            has_traj20,
            _cap: cap,
            _holes: holes,
            deep_q_abs,
            traj_20_digs,
            flux_base,
            extra,
            active,
            n_active: n_act as u8,
        });
    }
    samples
}

fn build_groups(samples: &[RawSample]) -> Vec<(usize, usize)> {
    let mut groups = Vec::new();
    if samples.is_empty() {
        return groups;
    }
    let mut start = 0usize;
    let mut cur = samples[0].group_id;
    for (i, s) in samples.iter().enumerate() {
        if s.group_id != cur {
            groups.push((start, i));
            start = i;
            cur = s.group_id;
        }
    }
    groups.push((start, samples.len()));
    groups
}

struct XorRng(u64);
impl XorRng {
    fn next_u64(&mut self) -> u64 {
        self.0 ^= self.0 << 13;
        self.0 ^= self.0 >> 7;
        self.0 ^= self.0 << 17;
        self.0
    }
    fn next_f32(&mut self) -> f32 {
        (self.next_u64() >> 40) as f32 / (1u64 << 24) as f32
    }
    fn shuffle<T>(&mut self, slice: &mut [T]) {
        for i in (1..slice.len()).rev() {
            let j = (self.next_u64() as usize) % (i + 1);
            slice.swap(i, j);
        }
    }
}

fn init_model(seed: u64) -> ResidualNnue {
    let mut rng = XorRng(seed);
    let mut m = ResidualNnue::zeros();
    for row in &mut m.w1 {
        for v in row.iter_mut() {
            *v = (rng.next_f32() - 0.5) * 0.16;
        }
    }
    for v in &mut m.b1 {
        *v = 0.5 + (rng.next_f32() - 0.5) * 0.2;
    }
    // w2, b2, delta_lin start at 0 so epoch 0 matches Flux exactly.
    m
}

/// Export a lines-scaled training model to milli-lines for `ResidualNnue::predict`.
fn export_milli_lines(m: &ResidualNnue) -> ResidualNnue {
    let mut out = m.clone();
    for v in &mut out.w2 {
        *v *= OUT_SCALE;
    }
    out.b2 *= OUT_SCALE;
    for v in &mut out.delta_lin {
        *v *= OUT_SCALE;
    }
    out
}

struct AdamState {
    m_w1: Vec<[f32; HIDDEN]>,
    v_w1: Vec<[f32; HIDDEN]>,
    m_b1: [f32; HIDDEN],
    v_b1: [f32; HIDDEN],
    m_w2: [f32; HIDDEN],
    v_w2: [f32; HIDDEN],
    m_b2: f32,
    v_b2: f32,
    m_lin: Vec<f32>,
    v_lin: Vec<f32>,
    t: f32,
}

impl AdamState {
    fn new() -> Self {
        Self {
            m_w1: vec![[0.0; HIDDEN]; FEAT_DIM],
            v_w1: vec![[0.0; HIDDEN]; FEAT_DIM],
            m_b1: [0.0; HIDDEN],
            v_b1: [0.0; HIDDEN],
            m_w2: [0.0; HIDDEN],
            v_w2: [0.0; HIDDEN],
            m_b2: 0.0,
            v_b2: 0.0,
            m_lin: vec![0.0; FEAT_DIM],
            v_lin: vec![0.0; FEAT_DIM],
            t: 0.0,
        }
    }

    #[allow(clippy::too_many_arguments)]
    fn step(
        &mut self,
        model: &mut ResidualNnue,
        g_w1: &mut Vec<[f32; HIDDEN]>,
        g_b1: &mut [f32; HIDDEN],
        g_w2: &mut [f32; HIDDEN],
        g_b2: &mut f32,
        g_lin: &mut Vec<f32>,
        touched: &[u16],
        touched_mark: &mut [bool],
        lr: f32,
    ) {
        self.t += 1.0;
        let b1 = 0.9f32;
        let b2 = 0.999f32;
        let eps = 1e-8f32;
        let bc1 = 1.0 - b1.powf(self.t);
        let bc2 = 1.0 - b2.powf(self.t);
        let inv_bc1 = 1.0 / bc1;
        let inv_bc2 = 1.0 / bc2;

        for &id in touched {
            let i = id as usize;
            touched_mark[i] = false;
            let g = g_lin[i];
            g_lin[i] = 0.0;
            self.m_lin[i] = b1 * self.m_lin[i] + (1.0 - b1) * g;
            self.v_lin[i] = b2 * self.v_lin[i] + (1.0 - b2) * g * g;
            let upd = (self.m_lin[i] * inv_bc1) / ((self.v_lin[i] * inv_bc2).sqrt() + eps);
            model.delta_lin[i] -= lr * (upd + WD * model.delta_lin[i]);

            for j in 0..HIDDEN {
                let gw = g_w1[i][j];
                g_w1[i][j] = 0.0;
                self.m_w1[i][j] = b1 * self.m_w1[i][j] + (1.0 - b1) * gw;
                self.v_w1[i][j] = b2 * self.v_w1[i][j] + (1.0 - b2) * gw * gw;
                let uw = (self.m_w1[i][j] * inv_bc1) / ((self.v_w1[i][j] * inv_bc2).sqrt() + eps);
                model.w1[i][j] -= lr * (uw + WD * model.w1[i][j]);
            }
        }
        for j in 0..HIDDEN {
            let gb = g_b1[j];
            g_b1[j] = 0.0;
            self.m_b1[j] = b1 * self.m_b1[j] + (1.0 - b1) * gb;
            self.v_b1[j] = b2 * self.v_b1[j] + (1.0 - b2) * gb * gb;
            let ub = (self.m_b1[j] * inv_bc1) / ((self.v_b1[j] * inv_bc2).sqrt() + eps);
            model.b1[j] -= lr * ub;

            let gw = g_w2[j];
            g_w2[j] = 0.0;
            self.m_w2[j] = b1 * self.m_w2[j] + (1.0 - b1) * gw;
            self.v_w2[j] = b2 * self.v_w2[j] + (1.0 - b2) * gw * gw;
            let uw = (self.m_w2[j] * inv_bc1) / ((self.v_w2[j] * inv_bc2).sqrt() + eps);
            model.w2[j] -= lr * (uw + WD * model.w2[j]);
        }
        let gb2 = *g_b2;
        *g_b2 = 0.0;
        self.m_b2 = b1 * self.m_b2 + (1.0 - b1) * gb2;
        self.v_b2 = b2 * self.v_b2 + (1.0 - b2) * gb2 * gb2;
        let ub2 = (self.m_b2 * inv_bc1) / ((self.v_b2 * inv_bc2).sqrt() + eps);
        model.b2 -= lr * ub2;
    }
}

/// Forward pass strictly in **lines** (`O(1)` scale).
#[inline]
fn forward_cache_lines(model: &ResidualNnue, s: &RawSample) -> (f32, [f32; HIDDEN], [f32; HIDDEN]) {
    let mut acc = model.b1;
    let mut lin = 0.0f32;
    for &id in &s.active[..s.n_active as usize] {
        let i = id as usize;
        lin += model.delta_lin[i];
        let row = &model.w1[i];
        for j in 0..HIDDEN {
            acc[j] += row[j];
        }
    }
    let mut h = [0.0f32; HIDDEN];
    let mut hs = model.b2;
    for j in 0..HIDDEN {
        let v = acc[j].clamp(0.0, 2.0);
        h[j] = v;
        hs += model.w2[j] * v;
    }
    (s.flux_base as f32 / OUT_SCALE + lin + hs, acc, h)
}

#[inline]
#[allow(clippy::too_many_arguments)]
fn backward_add(
    model: &ResidualNnue,
    s: &RawSample,
    grad_pred: f32,
    acc: &[f32; HIDDEN],
    h: &[f32; HIDDEN],
    g_w1: &mut Vec<[f32; HIDDEN]>,
    g_b1: &mut [f32; HIDDEN],
    g_w2: &mut [f32; HIDDEN],
    g_b2: &mut f32,
    g_lin: &mut Vec<f32>,
    touched: &mut Vec<u16>,
    touched_mark: &mut [bool],
) {
    *g_b2 += grad_pred;
    let mut dh = [0.0f32; HIDDEN];
    for j in 0..HIDDEN {
        g_w2[j] += grad_pred * h[j];
        if acc[j] > 0.0 && acc[j] < 2.0 {
            let d = grad_pred * model.w2[j];
            dh[j] = d;
            g_b1[j] += d;
        }
    }
    for &id in &s.active[..s.n_active as usize] {
        let i = id as usize;
        if !touched_mark[i] {
            touched_mark[i] = true;
            touched.push(id);
        }
        g_lin[i] += grad_pred;
        let row = &mut g_w1[i];
        for j in 0..HIDDEN {
            row[j] += dh[j];
        }
    }
}

#[inline]
fn huber(err: f32, delta: f32) -> (f32, f32) {
    let ae = err.abs();
    if ae <= delta {
        (0.5 * err * err, err)
    } else {
        (delta * (ae - 0.5 * delta), delta * err.signum())
    }
}

fn cosine_lr(epoch: usize, step: usize, steps_per_epoch: usize) -> f32 {
    let tot = (EPOCHS * steps_per_epoch).max(1) as f32;
    let cur = (epoch * steps_per_epoch + step) as f32;
    let p = (cur / tot).clamp(0.0, 1.0);
    LR_MIN + 0.5 * (LR_MAX - LR_MIN) * (1.0 + (std::f32::consts::PI * p).cos())
}

fn check_finite(m: &ResidualNnue, name: &str) {
    for row in &m.w1 {
        for &v in row {
            assert!(v.is_finite(), "{name} non-finite w1");
        }
    }
    for &v in &m.b1 {
        assert!(v.is_finite(), "{name} non-finite b1");
    }
    for &v in &m.w2 {
        assert!(v.is_finite(), "{name} non-finite w2");
    }
    assert!(m.b2.is_finite(), "{name} non-finite b2");
    for &v in &m.delta_lin {
        assert!(v.is_finite(), "{name} non-finite delta_lin");
    }
}

fn pearson(xs: &[f64], ys: &[f64]) -> f64 {
    let n = xs.len();
    if n < 2 {
        return 0.0;
    }
    let mx = xs.iter().sum::<f64>() / n as f64;
    let my = ys.iter().sum::<f64>() / n as f64;
    let mut num = 0.0;
    let mut dx2 = 0.0;
    let mut dy2 = 0.0;
    for i in 0..n {
        let dx = xs[i] - mx;
        let dy = ys[i] - my;
        num += dx * dy;
        dx2 += dx * dx;
        dy2 += dy * dy;
    }
    let den = (dx2 * dy2).sqrt();
    if den > 0.0 { num / den } else { 0.0 }
}

/// Evaluates an **exported (milli-lines)** model against `val_groups`.
fn eval_teacher_val(
    model: Option<&ResidualNnue>,
    samples: &[RawSample],
    groups: &[(usize, usize)],
    q_offset: f32,
) -> (f64, f64, f64, f64) {
    let mut pred_diffs = Vec::new();
    let mut targ_diffs = Vec::new();
    let mut sign_ok = 0usize;
    let mut sign_tot = 0usize;
    let mut val_sq = 0.0f64;
    let mut val_n = 0usize;

    for &(st, en) in groups {
        let mut scores = Vec::with_capacity(en - st);
        let mut qts = Vec::with_capacity(en - st);
        for s in &samples[st..en] {
            let p = match model {
                Some(m) => m.forward_from_active(s.flux_base, &s.active[..s.n_active as usize]),
                None => s.flux_base as f32,
            };
            let sc = p + s.extra - 920.0 * s.dug as f32;
            let qt = s.deep_q_abs + q_offset;
            let err = (sc - qt) as f64 / OUT_SCALE as f64;
            val_sq += err * err;
            val_n += 1;
            scores.push(sc);
            qts.push(qt);
        }
        for i in 0..scores.len() {
            for j in (i + 1)..scores.len() {
                let dt = (qts[i] - qts[j]) as f64;
                let dp = (scores[i] - scores[j]) as f64;
                pred_diffs.push(dp);
                targ_diffs.push(dt);
                if dt.abs() >= 100.0 {
                    sign_tot += 1;
                    if (dp >= 0.0) == (dt >= 0.0) {
                        sign_ok += 1;
                    }
                }
            }
        }
    }
    let val_rmse = (val_sq / val_n.max(1) as f64).sqrt();
    let pair_r = pearson(&pred_diffs, &targ_diffs);
    let pair_sign = if sign_tot > 0 { sign_ok as f64 / sign_tot as f64 } else { 0.0 };
    let pair_rmse = (pred_diffs
        .iter()
        .zip(targ_diffs.iter())
        .map(|(p, t)| ((p - t) / OUT_SCALE as f64).powi(2))
        .sum::<f64>()
        / pred_diffs.len().max(1) as f64)
        .sqrt();
    (val_rmse, pair_rmse, pair_r, pair_sign)
}

/// Evaluates an **exported (milli-lines)** model on single-trajectory 20-step digs RMSE (lines).
fn eval_single_rmse(model: Option<&ResidualNnue>, samples: &[RawSample], idxs: &[usize], offset: f32) -> f64 {
    let mut sq = 0.0f64;
    for &idx in idxs {
        let s = &samples[idx];
        let p = match model {
            Some(m) => m.forward_from_active(s.flux_base, &s.active[..s.n_active as usize]),
            None => s.flux_base as f32,
        };
        let y = offset - OUT_SCALE * s.traj_20_digs;
        let e = (p - y) as f64 / OUT_SCALE as f64;
        sq += e * e;
    }
    (sq / idxs.len().max(1) as f64).sqrt()
}

fn weight_stats_ml(exported: &ResidualNnue, samples: &[RawSample], val_groups: &[(usize, usize)]) -> (f32, f32, f64) {
    let max_abs_delta_lin_ml = exported
        .delta_lin
        .iter()
        .fold(0.0f32, |acc, &v| acc.max(v.abs()));
    let max_abs_w2_ml = exported.w2.iter().fold(0.0f32, |acc, &v| acc.max(v.abs()));
    let mut sum_abs_res = 0.0f64;
    let mut cnt = 0usize;
    for &(st, en) in val_groups {
        for s in &samples[st..en] {
            let p = exported.forward_from_active(s.flux_base, &s.active[..s.n_active as usize]);
            sum_abs_res += (p - s.flux_base as f32).abs() as f64;
            cnt += 1;
        }
    }
    (max_abs_delta_lin_ml, max_abs_w2_ml, sum_abs_res / cnt.max(1) as f64)
}

fn train_single(
    samples: &[RawSample],
    train_idx: &[usize],
    val_idx: &[usize],
    single_offset: f32,
) -> (ResidualNnue, usize, f64, f64, f64) {
    let t0 = Instant::now();
    let mut model = init_model(0x51A6_1E00_2026_1221);
    let mut adam = AdamState::new();
    let mut g_w1 = vec![[0.0f32; HIDDEN]; FEAT_DIM];
    let mut g_b1 = [0.0f32; HIDDEN];
    let mut g_w2 = [0.0f32; HIDDEN];
    let mut g_b2 = 0.0f32;
    let mut g_lin = vec![0.0f32; FEAT_DIM];
    let mut touched = Vec::with_capacity(1024);
    let mut mark = vec![false; FEAT_DIM];
    let mut order = train_idx.to_vec();
    let mut rng = XorRng(0xDEAD_BEEF_1111_2222);
    let bs = 64usize;
    let spe = order.len().div_ceil(bs);

    let mut best_model = export_milli_lines(&model);
    let mut best_va_rmse = eval_single_rmse(Some(&best_model), samples, val_idx, single_offset);
    let mut best_epoch = 0usize;

    for ep in 1..=EPOCHS {
        rng.shuffle(&mut order);
        for (si, chunk) in order.chunks(bs).enumerate() {
            let lr = cosine_lr(ep - 1, si, spe);
            let inv_n = 1.0 / chunk.len() as f32;
            for &idx in chunk {
                let s = &samples[idx];
                let (pred_lines, acc, h) = forward_cache_lines(&model, s);
                let y_lines = (single_offset - OUT_SCALE * s.traj_20_digs) / OUT_SCALE;
                let (_, g_err) = huber(pred_lines - y_lines, 2.0);
                let gp = g_err * inv_n;
                backward_add(
                    &model, s, gp, &acc, &h,
                    &mut g_w1, &mut g_b1, &mut g_w2, &mut g_b2, &mut g_lin,
                    &mut touched, &mut mark,
                );
            }
            adam.step(&mut model, &mut g_w1, &mut g_b1, &mut g_w2, &mut g_b2, &mut g_lin, &touched, &mut mark, lr);
            touched.clear();
        }
        let exp = export_milli_lines(&model);
        let va_rmse = eval_single_rmse(Some(&exp), samples, val_idx, single_offset);
        if ep == 1 || ep % 5 == 0 || va_rmse < best_va_rmse {
            eprintln!("[nnue_single] ep {ep:2}/{EPOCHS} val_rmse={va_rmse:.4} (best={best_va_rmse:.4} @ ep {best_epoch})");
        }
        if va_rmse < best_va_rmse {
            best_va_rmse = va_rmse;
            best_epoch = ep;
            best_model = exp;
        }
    }
    check_finite(&best_model, "nnue_single");
    let tr_rmse = eval_single_rmse(Some(&best_model), samples, train_idx, single_offset);
    (best_model, best_epoch, tr_rmse, best_va_rmse, t0.elapsed().as_secs_f64())
}

fn train_teacher(
    samples: &[RawSample],
    train_groups: &[(usize, usize)],
    val_groups: &[(usize, usize)],
    q_offset: f32,
    use_pairwise: bool,
    seed: u64,
    name: &str,
) -> (ResidualNnue, usize, f64) {
    let t0 = Instant::now();
    let mut model = init_model(seed);
    let mut adam = AdamState::new();
    let mut g_w1 = vec![[0.0f32; HIDDEN]; FEAT_DIM];
    let mut g_b1 = [0.0f32; HIDDEN];
    let mut g_w2 = [0.0f32; HIDDEN];
    let mut g_b2 = 0.0f32;
    let mut g_lin = vec![0.0f32; FEAT_DIM];
    let mut touched = Vec::with_capacity(2048);
    let mut mark = vec![false; FEAT_DIM];
    let mut order: Vec<usize> = (0..train_groups.len()).collect();
    let mut rng = XorRng(seed ^ 0x9E37_79B9_7F4A_7C15);
    let bs = 16usize;
    let spe = order.len().div_ceil(bs);

    let mut preds: Vec<f32> = Vec::with_capacity(16);
    let mut accs: Vec<[f32; HIDDEN]> = Vec::with_capacity(16);
    let mut hs: Vec<[f32; HIDDEN]> = Vec::with_capacity(16);
    let mut g_preds: Vec<f32> = Vec::with_capacity(16);

    let mut best_model = export_milli_lines(&model);
    let (v0, p0, _, _) = eval_teacher_val(Some(&best_model), samples, val_groups, q_offset);
    let mut best_metric = if use_pairwise { p0 } else { v0 };
    let mut best_epoch = 0usize;

    for ep in 1..=EPOCHS {
        rng.shuffle(&mut order);
        for (si, chunk) in order.chunks(bs).enumerate() {
            let lr = cosine_lr(ep - 1, si, spe);
            let mut tot_val_n = 0usize;
            let mut tot_pair_n = 0usize;
            for &gi in chunk {
                let (st, en) = train_groups[gi];
                let m = en - st;
                tot_val_n += m;
                if use_pairwise && m >= 2 {
                    tot_pair_n += m * (m - 1) / 2;
                }
            }
            let val_scale = if use_pairwise {
                VAL_ANCHOR / tot_val_n.max(1) as f32
            } else {
                1.0 / tot_val_n.max(1) as f32
            };
            let pair_scale = if use_pairwise && tot_pair_n > 0 {
                1.0 / tot_pair_n as f32
            } else {
                0.0
            };

            for &gi in chunk {
                let (st, en) = train_groups[gi];
                let m = en - st;
                preds.clear();
                accs.clear();
                hs.clear();
                g_preds.clear();
                g_preds.resize(m, 0.0);
                for k in 0..m {
                    let s = &samples[st + k];
                    let (p, a, h) = forward_cache_lines(&model, s);
                    preds.push(p);
                    accs.push(a);
                    hs.push(h);
                }
                // Value term (in lines)
                for k in 0..m {
                    let s = &samples[st + k];
                    let sc_lines = preds[k] + (s.extra - 920.0 * s.dug as f32) / OUT_SCALE;
                    let qt_lines = (s.deep_q_abs + q_offset) / OUT_SCALE;
                    let (_, ge) = huber(sc_lines - qt_lines, 1.5);
                    g_preds[k] += ge * val_scale;
                }
                // Pairwise term (in lines)
                if use_pairwise && m >= 2 {
                    for i in 0..m {
                        let si_s = &samples[st + i];
                        let sci_lines = preds[i] + (si_s.extra - 920.0 * si_s.dug as f32) / OUT_SCALE;
                        for j in (i + 1)..m {
                            let sj_s = &samples[st + j];
                            let scj_lines = preds[j] + (sj_s.extra - 920.0 * sj_s.dug as f32) / OUT_SCALE;
                            let dt_lines = (si_s.deep_q_abs - sj_s.deep_q_abs) / OUT_SCALE;
                            let (_, ge) = huber((sci_lines - scj_lines) - dt_lines, 1.0);
                            let g = ge * pair_scale;
                            g_preds[i] += g;
                            g_preds[j] -= g;
                        }
                    }
                }
                for k in 0..m {
                    backward_add(
                        &model,
                        &samples[st + k],
                        g_preds[k],
                        &accs[k],
                        &hs[k],
                        &mut g_w1,
                        &mut g_b1,
                        &mut g_w2,
                        &mut g_b2,
                        &mut g_lin,
                        &mut touched,
                        &mut mark,
                    );
                }
            }
            adam.step(&mut model, &mut g_w1, &mut g_b1, &mut g_w2, &mut g_b2, &mut g_lin, &touched, &mut mark, lr);
            touched.clear();
        }
        let exp = export_milli_lines(&model);
        let (vr, pr, r, sg) = eval_teacher_val(Some(&exp), samples, val_groups, q_offset);
        let cur = if use_pairwise { pr } else { vr };
        let improved = cur < best_metric;
        if ep == 1 || ep % 5 == 0 || improved {
            eprintln!(
                "[{name}] ep {ep:2}/{EPOCHS} val_rmse={vr:.4} pair_rmse={pr:.4} r={r:.4} sign={sg:.4}{}",
                if improved { " *best*" } else { "" }
            );
        }
        if improved {
            best_metric = cur;
            best_epoch = ep;
            best_model = exp;
        }
    }
    check_finite(&best_model, name);
    (best_model, best_epoch, t0.elapsed().as_secs_f64())
}

#[derive(Serialize)]
struct TeacherEval {
    val_rmse_lines: f64,
    pair_rmse_lines: f64,
    pair_pearson_r: f64,
    pair_sign_acc_ge100ml: f64,
}

#[derive(Serialize)]
struct ModelWeightStats {
    best_epoch: usize,
    max_abs_delta_lin_ml: f32,
    max_abs_w2_ml: f32,
    mean_abs_residual_ml: f64,
}

#[derive(Serialize)]
struct TrainMetrics {
    out_scale: f32,
    feat_dim: usize,
    hidden: usize,
    epochs: usize,
    lr_max: f32,
    lr_min: f32,
    wd: f32,
    val_anchor: f32,
    n_samples_total: usize,
    n_train_groups: usize,
    n_val_groups: usize,
    n_single_train: usize,
    n_single_val: usize,
    q_offset_ml: f32,
    single_offset_ml: f32,
    single_flux_val_rmse_lines: f64,
    single_nnue_train_rmse_lines: f64,
    single_nnue_val_rmse_lines: f64,
    train_s_single: f64,
    train_s_val: f64,
    train_s_pair: f64,
    stats_single: ModelWeightStats,
    stats_val: ModelWeightStats,
    stats_pair: ModelWeightStats,
    val_flux: TeacherEval,
    val_nnue_single: TeacherEval,
    val_nnue_val: TeacherEval,
    val_nnue_pair: TeacherEval,
}

fn main() {
    let geom = Geom::new();
    let res_dir = "research/neon_pairwise_nnue/results";
    let mod_dir = "research/neon_pairwise_nnue/models";
    fs::create_dir_all(mod_dir).unwrap();

    let samples = load_dataset(&format!("{res_dir}/dev_dataset.bin"), &geom);
    let all_groups = build_groups(&samples);
    let mut train_groups = Vec::new();
    let mut val_groups = Vec::new();
    for g in all_groups {
        if samples[g.0].game_idx < TRAIN_GAME_SPLIT {
            train_groups.push(g);
        } else {
            val_groups.push(g);
        }
    }
    let mut single_train = Vec::new();
    let mut single_val = Vec::new();
    for (i, s) in samples.iter().enumerate() {
        if s.is_played == 1 && s.has_traj20 == 1 {
            if s.game_idx < TRAIN_GAME_SPLIT {
                single_train.push(i);
            } else {
                single_val.push(i);
            }
        }
    }

    // Align target offsets to Flux coordinate frame on TRAIN split only.
    let mut q_sum = 0.0f64;
    let mut q_n = 0usize;
    for &(st, en) in &train_groups {
        for s in &samples[st..en] {
            q_sum += (s.flux_base as f32 + s.extra - 920.0 * s.dug as f32 - s.deep_q_abs) as f64;
            q_n += 1;
        }
    }
    let q_offset = (q_sum / q_n.max(1) as f64) as f32;

    let mut s_sum = 0.0f64;
    for &i in &single_train {
        let s = &samples[i];
        s_sum += (s.flux_base as f32 + OUT_SCALE * s.traj_20_digs) as f64;
    }
    let single_offset = (s_sum / single_train.len().max(1) as f64) as f32;

    eprintln!(
        "[train] loaded {} samples | train_groups={} val_groups={} | single_tr={} single_va={} | q_off={:.1} single_off={:.1} | OUT_SCALE={:.0}",
        samples.len(),
        train_groups.len(),
        val_groups.len(),
        single_train.len(),
        single_val.len(),
        q_offset,
        single_offset,
        OUT_SCALE,
    );

    let (m_single, ep_single, s_tr_rmse, s_va_rmse, t_single) =
        train_single(&samples, &single_train, &single_val, single_offset);
    let s_flux_va = eval_single_rmse(None, &samples, &single_val, single_offset);
    m_single.save(&format!("{mod_dir}/nnue_single.bin")).unwrap();
    let (s_dl, s_w2, s_res) = weight_stats_ml(&m_single, &samples, &val_groups);
    eprintln!(
        "[train] nnue_single best_ep={ep_single} ({t_single:.2}s) | single val RMSE flux={s_flux_va:.4} -> {s_va_rmse:.4} | max_dl={s_dl:.1}ml max_w2={s_w2:.1}ml mean_res={s_res:.1}ml"
    );

    let (m_val, ep_val, t_val) = train_teacher(
        &samples,
        &train_groups,
        &val_groups,
        q_offset,
        false,
        0xCAFE_BABE_0001_0002,
        "nnue_val",
    );
    m_val.save(&format!("{mod_dir}/nnue_val.bin")).unwrap();
    let (v_dl, v_w2, v_res) = weight_stats_ml(&m_val, &samples, &val_groups);
    eprintln!(
        "[train] nnue_val best_ep={ep_val} ({t_val:.2}s) | max_dl={v_dl:.1}ml max_w2={v_w2:.1}ml mean_res={v_res:.1}ml"
    );

    let (m_pair, ep_pair, t_pair) = train_teacher(
        &samples,
        &train_groups,
        &val_groups,
        q_offset,
        true,
        0xCAFE_BABE_0003_0004,
        "nnue_pair",
    );
    m_pair.save(&format!("{mod_dir}/nnue_pair.bin")).unwrap();
    let (p_dl, p_w2, p_res) = weight_stats_ml(&m_pair, &samples, &val_groups);
    eprintln!(
        "[train] nnue_pair best_ep={ep_pair} ({t_pair:.2}s) | max_dl={p_dl:.1}ml max_w2={p_w2:.1}ml mean_res={p_res:.1}ml"
    );

    let to_ev = |t: (f64, f64, f64, f64)| TeacherEval {
        val_rmse_lines: t.0,
        pair_rmse_lines: t.1,
        pair_pearson_r: t.2,
        pair_sign_acc_ge100ml: t.3,
    };
    let ev_flux = to_ev(eval_teacher_val(None, &samples, &val_groups, q_offset));
    let ev_single = to_ev(eval_teacher_val(Some(&m_single), &samples, &val_groups, q_offset));
    let ev_val = to_ev(eval_teacher_val(Some(&m_val), &samples, &val_groups, q_offset));
    let ev_pair = to_ev(eval_teacher_val(Some(&m_pair), &samples, &val_groups, q_offset));

    eprintln!(
        "[val teacher] flux: r={:.4} sign={:.4} prmse={:.4} | single: r={:.4} sign={:.4} prmse={:.4} | val: r={:.4} sign={:.4} prmse={:.4} | pair: r={:.4} sign={:.4} prmse={:.4}",
        ev_flux.pair_pearson_r, ev_flux.pair_sign_acc_ge100ml, ev_flux.pair_rmse_lines,
        ev_single.pair_pearson_r, ev_single.pair_sign_acc_ge100ml, ev_single.pair_rmse_lines,
        ev_val.pair_pearson_r, ev_val.pair_sign_acc_ge100ml, ev_val.pair_rmse_lines,
        ev_pair.pair_pearson_r, ev_pair.pair_sign_acc_ge100ml, ev_pair.pair_rmse_lines,
    );

    let metrics = TrainMetrics {
        out_scale: OUT_SCALE,
        feat_dim: FEAT_DIM,
        hidden: HIDDEN,
        epochs: EPOCHS,
        lr_max: LR_MAX,
        lr_min: LR_MIN,
        wd: WD,
        val_anchor: VAL_ANCHOR,
        n_samples_total: samples.len(),
        n_train_groups: train_groups.len(),
        n_val_groups: val_groups.len(),
        n_single_train: single_train.len(),
        n_single_val: single_val.len(),
        q_offset_ml: q_offset,
        single_offset_ml: single_offset,
        single_flux_val_rmse_lines: s_flux_va,
        single_nnue_train_rmse_lines: s_tr_rmse,
        single_nnue_val_rmse_lines: s_va_rmse,
        train_s_single: t_single,
        train_s_val: t_val,
        train_s_pair: t_pair,
        stats_single: ModelWeightStats {
            best_epoch: ep_single,
            max_abs_delta_lin_ml: s_dl,
            max_abs_w2_ml: s_w2,
            mean_abs_residual_ml: s_res,
        },
        stats_val: ModelWeightStats {
            best_epoch: ep_val,
            max_abs_delta_lin_ml: v_dl,
            max_abs_w2_ml: v_w2,
            mean_abs_residual_ml: v_res,
        },
        stats_pair: ModelWeightStats {
            best_epoch: ep_pair,
            max_abs_delta_lin_ml: p_dl,
            max_abs_w2_ml: p_w2,
            mean_abs_residual_ml: p_res,
        },
        val_flux: ev_flux,
        val_nnue_single: ev_single,
        val_nnue_val: ev_val,
        val_nnue_pair: ev_pair,
    };
    fs::write(
        format!("{res_dir}/train_metrics.json"),
        serde_json::to_string_pretty(&metrics).unwrap(),
    )
    .unwrap();
}
