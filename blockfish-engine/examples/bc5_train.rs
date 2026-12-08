//! Pure-Rust AdamW Trainer for BC-5 Search-Distilled SpatialValueModel
//!
//! Warm-starts from `models/spatial_bc4.txt` and trains on `bc5_collect` TSV files
//! (`VAL` states + `PAIR` H=10/B=36 preference pairs) with:
//!   - Huber value loss against `y = alpha * V_pimc + (1 - alpha) * L_rem`
//!   - Logistic pairwise ranking loss on `(a0_best, a1_alt)` from H=10/B=36
//!   - L2 anchor regularization toward BC-4 (`lambda * ||theta - theta_bc4||^2`)
//!   - Game-disjoint 90/10 train/val split (`seed % 10 == 0` -> val)
//!
//! CLI:
//!   `bc5_train --grad-check`
//!   `bc5_train <data_dir> <out_model_path> [epochs=12] [lr=1e-3] [w_rank=0.35] [l2_anchor=1e-3]`

use blockfish::ai::{
    fast::{FastBoard, EMPTY_ROW},
    spatial_val::{extract_spatial_features_ex, DENSE_DIM, SPARSE_DIM, SPATIAL_H1, SPATIAL_H2},
    SpatialValueModel,
};
use std::fs::File;
use std::io::{BufRead, BufReader};
use std::time::Instant;

const PINNED_MODEL_PATH: &str = "models/spatial_bc4.txt";

struct SampleFeat {
    bits: Vec<u16>,
    dense: [f32; DENSE_DIM],
}

struct ValEx {
    seed: u64,
    feat: SampleFeat,
    target: f32,
}

struct PairEx {
    seed: u64,
    f0: SampleFeat, // H=10/B=36 winner (should have LOWER pred)
    f1: SampleFeat, // H=10/B=36 runner-up (should have HIGHER pred)
    margin: f32,
}

fn decode_board_hex(hex: &str, g_rows: u8) -> FastBoard {
    let mut b = FastBoard::empty();
    if hex == "-" || hex.is_empty() {
        b.rows = g_rows;
        b.garbage_rows = g_rows;
        return b;
    }
    let mut max_r = 0usize;
    for (r, tok) in hex.split(':').enumerate() {
        if r >= 32 { break; }
        let mask = u16::from_str_radix(tok, 16).unwrap_or(0) & 0x3FF;
        b.data[r] = EMPTY_ROW | mask;
        if mask != 0 {
            max_r = r + 1;
        }
    }
    b.rows = (max_r as u8).max(g_rows);
    b.garbage_rows = g_rows;
    b
}

fn extract_feat(hex: &str, rem_g: u16, g_rows: u8, in_hand: i8, avail_mask: u8, compute_pe: bool) -> SampleFeat {
    let b = decode_board_hex(hex, g_rows);
    let ih = if in_hand >= 0 { Some(in_hand as u8) } else { None };
    let mut active_bits = [0u16; SPARSE_DIM];
    let mut dense = [0.0f32; DENSE_DIM];
    let n_act = extract_spatial_features_ex(&b, rem_g, ih, avail_mask, compute_pe, &mut active_bits, &mut dense);
    SampleFeat {
        bits: active_bits[..n_act].to_vec(),
        dense,
    }
}

struct ForwardCache {
    pred: f32,
    z: [f32; DENSE_DIM],
    zm: [f32; DENSE_DIM],
    h1: [f32; SPATIAL_H1],
    c1: [f32; SPATIAL_H1],
    h2: [f32; SPATIAL_H2],
    c2: [f32; SPATIAL_H2],
    d_sat_d_mlp: f32,
}

fn forward(m: &SpatialValueModel, f: &SampleFeat) -> ForwardCache {
    let mut z = [0.0f32; DENSE_DIM];
    let mut zm = [0.0f32; DENSE_DIM];
    let mut lin = m.lin_bias;
    for &b in &f.bits {
        lin += m.lin_sparse[b as usize];
    }
    let mut h1 = m.b1;
    for &b in &f.bits {
        let row = &m.w_sparse[b as usize];
        for h in 0..SPATIAL_H1 {
            h1[h] += row[h];
        }
    }
    for j in 0..DENSE_DIM {
        let zj = (f.dense[j] - m.dense_mean[j]) * m.dense_inv_std[j];
        z[j] = zj;
        lin += m.lin_dense[j] * zj;
        let zmj = zj.clamp(-3.0, 3.0);
        zm[j] = zmj;
        if zmj != 0.0 {
            let row = &m.w_dense[j];
            for h in 0..SPATIAL_H1 {
                h1[h] += zmj * row[h];
            }
        }
    }
    let mut c1 = [0.0f32; SPATIAL_H1];
    let mut h2 = m.b2;
    for i in 0..SPATIAL_H1 {
        let a1 = h1[i];
        if a1 > 0.0 {
            let ci = a1.min(6.0);
            c1[i] = ci;
            let row = &m.w2[i];
            for k in 0..SPATIAL_H2 {
                h2[k] += ci * row[k];
            }
        }
    }
    let mut c2 = [0.0f32; SPATIAL_H2];
    let mut mlp = m.b3;
    for k in 0..SPATIAL_H2 {
        let a2 = h2[k];
        if a2 > 0.0 {
            let ck = a2.min(6.0);
            c2[k] = ck;
            mlp += ck * m.w3[k];
        }
    }
    let denom = 1.0 + mlp.abs() / 5.0;
    let mlp_sat = mlp / denom;
    let d_sat_d_mlp = 1.0 / (denom * denom);
    ForwardCache {
        pred: lin + mlp_sat,
        z,
        zm,
        h1,
        c1,
        h2,
        c2,
        d_sat_d_mlp,
    }
}

struct Grads {
    lin_bias: f32,
    lin_sparse: [f32; SPARSE_DIM],
    lin_dense: [f32; DENSE_DIM],
    b1: [f32; SPATIAL_H1],
    w_sparse: Box<[[f32; SPATIAL_H1]; SPARSE_DIM]>,
    w_dense: Box<[[f32; SPATIAL_H1]; DENSE_DIM]>,
    b2: [f32; SPATIAL_H2],
    w2: Box<[[f32; SPATIAL_H2]; SPATIAL_H1]>,
    b3: f32,
    w3: [f32; SPATIAL_H2],
}

impl Grads {
    fn zeros() -> Self {
        Self {
            lin_bias: 0.0,
            lin_sparse: [0.0; SPARSE_DIM],
            lin_dense: [0.0; DENSE_DIM],
            b1: [0.0; SPATIAL_H1],
            w_sparse: Box::new([[0.0; SPATIAL_H1]; SPARSE_DIM]),
            w_dense: Box::new([[0.0; SPATIAL_H1]; DENSE_DIM]),
            b2: [0.0; SPATIAL_H2],
            w2: Box::new([[0.0; SPATIAL_H2]; SPATIAL_H1]),
            b3: 0.0,
            w3: [0.0; SPATIAL_H2],
        }
    }
    fn clear(&mut self) {
        self.lin_bias = 0.0;
        self.lin_sparse.fill(0.0);
        self.lin_dense.fill(0.0);
        self.b1.fill(0.0);
        for r in self.w_sparse.iter_mut() { r.fill(0.0); }
        for r in self.w_dense.iter_mut() { r.fill(0.0); }
        self.b2.fill(0.0);
        for r in self.w2.iter_mut() { r.fill(0.0); }
        self.b3 = 0.0;
        self.w3.fill(0.0);
    }
}

fn backward(m: &SpatialValueModel, f: &SampleFeat, c: &ForwardCache, d_pred: f32, g: &mut Grads) {
    // Linear head
    g.lin_bias += d_pred;
    for &b in &f.bits {
        g.lin_sparse[b as usize] += d_pred;
    }
    for j in 0..DENSE_DIM {
        g.lin_dense[j] += d_pred * c.z[j];
    }

    // MLP output
    let d_mlp = d_pred * c.d_sat_d_mlp;
    g.b3 += d_mlp;
    let mut d_h2 = [0.0f32; SPATIAL_H2];
    for k in 0..SPATIAL_H2 {
        g.w3[k] += d_mlp * c.c2[k];
        if c.h2[k] > 0.0 && c.h2[k] < 6.0 {
            d_h2[k] = d_mlp * m.w3[k];
            g.b2[k] += d_h2[k];
        }
    }

    let mut d_h1 = [0.0f32; SPATIAL_H1];
    for i in 0..SPATIAL_H1 {
        let ci = c.c1[i];
        let active1 = c.h1[i] > 0.0 && c.h1[i] < 6.0;
        if ci > 0.0 || active1 {
            let mut sum = 0.0f32;
            for k in 0..SPATIAL_H2 {
                let dk = d_h2[k];
                if dk != 0.0 {
                    if ci > 0.0 {
                        g.w2[i][k] += ci * dk;
                    }
                    if active1 {
                        sum += dk * m.w2[i][k];
                    }
                }
            }
            if active1 {
                d_h1[i] = sum;
                g.b1[i] += sum;
            }
        }
    }

    for &b in &f.bits {
        let row = &mut g.w_sparse[b as usize];
        for h in 0..SPATIAL_H1 {
            row[h] += d_h1[h];
        }
    }
    for j in 0..DENSE_DIM {
        let zmj = c.zm[j];
        if zmj != 0.0 {
            let row = &mut g.w_dense[j];
            for h in 0..SPATIAL_H1 {
                row[h] += zmj * d_h1[h];
            }
        }
    }
}

struct AdamState {
    m: Grads,
    v: Grads,
    t: u64,
}

impl AdamState {
    fn new() -> Self {
        Self { m: Grads::zeros(), v: Grads::zeros(), t: 0 }
    }
    #[inline]
    fn step_scalar(w: &mut f32, w0: f32, grad: f32, ms: &mut f32, vs: &mut f32, lr: f32, bc1: f32, bc2: f32, l2_anchor: f32) {
        let g = (grad + l2_anchor * (*w - w0)).clamp(-5.0, 5.0);
        *ms = 0.9 * *ms + 0.1 * g;
        *vs = 0.999 * *vs + 0.001 * g * g;
        let m_hat = *ms / bc1;
        let v_hat = *vs / bc2;
        *w -= lr * m_hat / (v_hat.sqrt() + 1e-8);
    }
    fn update(&mut self, model: &mut SpatialValueModel, anchor: &SpatialValueModel, g: &Grads, scale: f32, lr: f32, l2_anchor: f32) {
        self.t += 1;
        let bc1 = 1.0 - 0.9f32.powi(self.t as i32);
        let bc2 = 1.0 - 0.999f32.powi(self.t as i32);
        Self::step_scalar(&mut model.lin_bias, anchor.lin_bias, g.lin_bias * scale, &mut self.m.lin_bias, &mut self.v.lin_bias, lr, bc1, bc2, l2_anchor);
        for i in 0..SPARSE_DIM {
            Self::step_scalar(&mut model.lin_sparse[i], anchor.lin_sparse[i], g.lin_sparse[i] * scale, &mut self.m.lin_sparse[i], &mut self.v.lin_sparse[i], lr, bc1, bc2, l2_anchor);
        }
        for j in 0..DENSE_DIM {
            Self::step_scalar(&mut model.lin_dense[j], anchor.lin_dense[j], g.lin_dense[j] * scale, &mut self.m.lin_dense[j], &mut self.v.lin_dense[j], lr, bc1, bc2, l2_anchor);
        }
        for h in 0..SPATIAL_H1 {
            Self::step_scalar(&mut model.b1[h], anchor.b1[h], g.b1[h] * scale, &mut self.m.b1[h], &mut self.v.b1[h], lr, bc1, bc2, l2_anchor);
        }
        for i in 0..SPARSE_DIM {
            for h in 0..SPATIAL_H1 {
                Self::step_scalar(&mut model.w_sparse[i][h], anchor.w_sparse[i][h], g.w_sparse[i][h] * scale, &mut self.m.w_sparse[i][h], &mut self.v.w_sparse[i][h], lr, bc1, bc2, l2_anchor);
            }
        }
        for j in 0..DENSE_DIM {
            for h in 0..SPATIAL_H1 {
                Self::step_scalar(&mut model.w_dense[j][h], anchor.w_dense[j][h], g.w_dense[j][h] * scale, &mut self.m.w_dense[j][h], &mut self.v.w_dense[j][h], lr, bc1, bc2, l2_anchor);
            }
        }
        for k in 0..SPATIAL_H2 {
            Self::step_scalar(&mut model.b2[k], anchor.b2[k], g.b2[k] * scale, &mut self.m.b2[k], &mut self.v.b2[k], lr, bc1, bc2, l2_anchor);
        }
        for i in 0..SPATIAL_H1 {
            for k in 0..SPATIAL_H2 {
                Self::step_scalar(&mut model.w2[i][k], anchor.w2[i][k], g.w2[i][k] * scale, &mut self.m.w2[i][k], &mut self.v.w2[i][k], lr, bc1, bc2, l2_anchor);
            }
        }
        Self::step_scalar(&mut model.b3, anchor.b3, g.b3 * scale, &mut self.m.b3, &mut self.v.b3, lr, bc1, bc2, l2_anchor);
        for k in 0..SPATIAL_H2 {
            Self::step_scalar(&mut model.w3[k], anchor.w3[k], g.w3[k] * scale, &mut self.m.w3[k], &mut self.v.w3[k], lr, bc1, bc2, l2_anchor);
        }
    }
}

fn huber_loss_and_grad(err: f32, delta: f32) -> (f32, f32) {
    let a = err.abs();
    if a <= delta {
        (0.5 * err * err, err)
    } else {
        (delta * (a - 0.5 * delta), delta * err.signum())
    }
}

fn run_grad_check() {
    let mut m = SpatialValueModel::load_from_file(PINNED_MODEL_PATH).expect("load bc4");
    m.fast_ready = false;
    let mut b = FastBoard::empty();
    for r in 0..5 { b.data[r] = EMPTY_ROW | (0x3FF & !(1u16 << (r % 10))); }
    b.rows = 5; b.garbage_rows = 5;
    let mut bits = [0u16; SPARSE_DIM];
    let mut dense = [0.0f32; DENSE_DIM];
    let n_act = extract_spatial_features_ex(&b, 50, Some(0), 0x7F, true, &mut bits, &mut dense);
    let f = SampleFeat { bits: bits[..n_act].to_vec(), dense };

    // Verify unfolded forward matches predict_extracted(fast_ready=true)
    let mut m_fast = SpatialValueModel::load_from_file(PINNED_MODEL_PATH).unwrap();
    m_fast.prepare_fast();
    let p_fast = m_fast.predict_extracted(&f.bits, &f.dense);
    let c = forward(&m, &f);
    assert!((p_fast - c.pred).abs() < 1e-4, "forward mismatch: fast={} unfolded={}", p_fast, c.pred);

    let mut g = Grads::zeros();
    backward(&m, &f, &c, 1.0, &mut g);

    let eps = 1e-3f32;
    let mut max_err = 0.0f32;
    // Direct checks on key tensors
    let check_fn = |f_set: &dyn Fn(&mut SpatialValueModel, f32), orig: f32, ana: f32, name: &str| -> f32 {
        let mut mc = SpatialValueModel::load_from_file(PINNED_MODEL_PATH).unwrap();
        mc.fast_ready = false;
        f_set(&mut mc, orig + eps);
        let hi = forward(&mc, &f).pred;
        f_set(&mut mc, orig - eps);
        let lo = forward(&mc, &f).pred;
        let num = (hi - lo) / (2.0 * eps);
        let err = (num - ana).abs();
        assert!(err < 5e-3, "grad mismatch {}: ana={} num={} err={}", name, ana, num, err);
        err
    };
    max_err = max_err.max(check_fn(&|mm, v| mm.lin_bias = v, m.lin_bias, g.lin_bias, "lin_bias"));
    max_err = max_err.max(check_fn(&|mm, v| mm.lin_dense[0] = v, m.lin_dense[0], g.lin_dense[0], "lin_dense[0]"));
    max_err = max_err.max(check_fn(&|mm, v| mm.b3 = v, m.b3, g.b3, "b3"));
    max_err = max_err.max(check_fn(&|mm, v| mm.w3[0] = v, m.w3[0], g.w3[0], "w3[0]"));
    max_err = max_err.max(check_fn(&|mm, v| mm.w2[0][0] = v, m.w2[0][0], g.w2[0][0], "w2[0][0]"));
    max_err = max_err.max(check_fn(&|mm, v| mm.w_dense[0][0] = v, m.w_dense[0][0], g.w_dense[0][0], "w_dense[0][0]"));
    let b0 = f.bits[0] as usize;
    max_err = max_err.max(check_fn(&|mm, v| mm.w_sparse[b0][0] = v, m.w_sparse[b0][0], g.w_sparse[b0][0], "w_sparse[b0][0]"));
    println!("GRAD CHECK PASSED! pred_fast={:.5} pred_unfolded={:.5} max_grad_err={:.6}", p_fast, c.pred, max_err);
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    if args.get(0).map(|s| s.as_str()) == Some("--grad-check") {
        run_grad_check();
        return;
    }

    let data_dir = args.get(0).map(|s| s.as_str()).expect("usage: bc5_train <data_dir> <out_model> [epochs] [lr] [w_val] [w_rank] [l2_anchor]");
    let out_model = args.get(1).map(|s| s.as_str()).expect("out_model required");
    let epochs: usize = args.get(2).and_then(|s| s.parse().ok()).unwrap_or(12);
    let base_lr: f32 = args.get(3).and_then(|s| s.parse().ok()).unwrap_or(5e-4);
    let w_val: f32 = args.get(4).and_then(|s| s.parse().ok()).unwrap_or(0.15);
    let w_rank: f32 = args.get(5).and_then(|s| s.parse().ok()).unwrap_or(1.0);
    let l2_anchor: f32 = args.get(6).and_then(|s| s.parse().ok()).unwrap_or(2e-3);

    let mut anchor = SpatialValueModel::load_from_file(PINNED_MODEL_PATH).expect("load bc4");
    anchor.prepare_fast();
    let compute_pe = anchor.needs_pe;
    anchor.fast_ready = false;

    let mut model = SpatialValueModel::load_from_file(PINNED_MODEL_PATH).expect("load bc4");
    model.fast_ready = false;

    let t0 = Instant::now();
    let mut train_vals: Vec<ValEx> = Vec::new();
    let mut val_vals: Vec<ValEx> = Vec::new();
    let mut train_pairs: Vec<PairEx> = Vec::new();
    let mut val_pairs: Vec<PairEx> = Vec::new();

    // Recursively load all *.tsv files under data_dir
    let mut tsv_paths = Vec::new();
    fn visit(dir: &std::path::Path, out: &mut Vec<std::path::PathBuf>) {
        if let Ok(rd) = std::fs::read_dir(dir) {
            for ent in rd.flatten() {
                let p = ent.path();
                if p.is_dir() { visit(&p, out); }
                else if p.extension().and_then(|e| e.to_str()) == Some("tsv") { out.push(p); }
            }
        }
    }
    visit(std::path::Path::new(data_dir), &mut tsv_paths);
    tsv_paths.sort();

    for path in &tsv_paths {
        let f = File::open(path).unwrap();
        for line in BufReader::new(f).lines().flatten() {
            let cols: Vec<&str> = line.split('\t').collect();
            if cols.is_empty() { continue; }
            if cols[0] == "VAL" && cols.len() >= 11 {
                let seed: u64 = cols[1].parse().unwrap_or(0);
                let l_rem: f32 = cols[4].parse().unwrap_or(0.0);
                let rem_g: u16 = cols[5].parse().unwrap_or(0);
                let g_rows: u8 = cols[6].parse().unwrap_or(0);
                let in_hand: i8 = cols[7].parse().unwrap_or(-1);
                let av: u8 = cols[8].parse().unwrap_or(0x7F);
                if rem_g == 0 { continue; }
                let feat = extract_feat(cols[10], rem_g, g_rows, in_hand, av, compute_pe);
                let ex = ValEx { seed, feat, target: l_rem };
                if seed % 10 == 0 { val_vals.push(ex); } else { train_vals.push(ex); }
            } else if cols[0] == "PAIR" && cols.len() >= 14 {
                let seed: u64 = cols[1].parse().unwrap_or(0);
                let margin_cp: i64 = cols[3].parse().unwrap_or(0);
                let margin = (margin_cp as f32 / 100.0).clamp(0.10, 2.0);
                let f0 = extract_feat(cols[8], cols[4].parse().unwrap_or(0), cols[5].parse().unwrap_or(0), cols[6].parse().unwrap_or(-1), cols[7].parse().unwrap_or(0x7F), compute_pe);
                let f1 = extract_feat(cols[13], cols[9].parse().unwrap_or(0), cols[10].parse().unwrap_or(0), cols[11].parse().unwrap_or(-1), cols[12].parse().unwrap_or(0x7F), compute_pe);
                let ex = PairEx { seed, f0, f1, margin };
                if seed % 10 == 0 { val_pairs.push(ex); } else { train_pairs.push(ex); }
            }
        }
    }

    println!(
        "Loaded {} TSV files in {:.1}s | train_val={}/{} | val_val={}/{} | train_pair={} val_pair={}",
        tsv_paths.len(), t0.elapsed().as_secs_f64(),
        train_vals.len(), train_vals.len() + val_vals.len(),
        val_vals.len(), train_vals.len() + val_vals.len(),
        train_pairs.len(), val_pairs.len()
    );

    let eval_metrics = |m: &SpatialValueModel, vs: &[ValEx], ps: &[PairEx]| -> (f32, f32, f32) {
        let mut sum_huber = 0.0f32;
        let mut sum_mae = 0.0f32;
        for ex in vs {
            let p = forward(m, &ex.feat).pred;
            let e = p - ex.target;
            sum_huber += huber_loss_and_grad(e, 2.0).0;
            sum_mae += e.abs();
        }
        let mut correct = 0usize;
        for ex in ps {
            let p0 = forward(m, &ex.f0).pred;
            let p1 = forward(m, &ex.f1).pred;
            if p0 < p1 { correct += 1; }
        }
        let n_v = vs.len().max(1) as f32;
        let n_p = ps.len().max(1) as f32;
        (sum_huber / n_v, sum_mae / n_v, 100.0 * correct as f32 / n_p)
    };

    let (h0, mae0, acc0) = eval_metrics(&model, &val_vals, &val_pairs);
    println!("Epoch  0 (BC-4 init): val_huber={:.4} val_mae={:.4} pcs | val_pair_acc={:.2}%", h0, mae0, acc0);

    let mut adam = AdamState::new();
    let mut grads = Grads::zeros();
    let batch_size = 128usize;
    let mut best_acc = acc0;
    let mut best_huber = h0;
    let mut best_model_saved = false;

    let mut v_idx: Vec<usize> = (0..train_vals.len()).collect();
    let mut p_idx: Vec<usize> = (0..train_pairs.len()).collect();
    let mut rng_state = 0x123456789ABCDEFu64;
    let mut next_u64 = || {
        rng_state ^= rng_state >> 12;
        rng_state ^= rng_state << 25;
        rng_state ^= rng_state >> 27;
        rng_state.wrapping_mul(0x2545F4914F6CDD1D)
    };

    for ep in 1..=epochs {
        let te = Instant::now();
        // Shuffle
        for i in (1..v_idx.len()).rev() { let j = (next_u64() as usize) % (i + 1); v_idx.swap(i, j); }
        for i in (1..p_idx.len()).rev() { let j = (next_u64() as usize) % (i + 1); p_idx.swap(i, j); }

        let lr = base_lr * 0.5 * (1.0 + (std::f32::consts::PI * (ep - 1) as f32 / epochs as f32).cos());
        let n_batches = (p_idx.len().max(v_idx.len()) + batch_size - 1) / batch_size;
        let mut v_cursor = 0usize;
        let mut p_cursor = 0usize;

        for _b_i in 0..n_batches {
            grads.clear();
            if w_val > 0.0 && !v_idx.is_empty() {
                let v_bs = batch_size.min(v_idx.len());
                for _ in 0..v_bs {
                    let vi = v_idx[v_cursor % v_idx.len()];
                    v_cursor += 1;
                    let ex = &train_vals[vi];
                    let c = forward(&model, &ex.feat);
                    let (_, g_val) = huber_loss_and_grad(c.pred - ex.target, 2.0);
                    backward(&model, &ex.feat, &c, (w_val * g_val) / (v_bs as f32), &mut grads);
                }
            }
            if w_rank > 0.0 && !p_idx.is_empty() {
                let p_bs = batch_size.min(p_idx.len());
                let temp = 0.5f32;
                for _ in 0..p_bs {
                    let pi = p_idx[p_cursor % p_idx.len()];
                    p_cursor += 1;
                    let ex = &train_pairs[pi];
                    let c0 = forward(&model, &ex.f0);
                    let c1 = forward(&model, &ex.f1);
                    let z_r = (c0.pred - c1.pred + 0.5 * ex.margin) / temp;
                    let sig = 1.0 / (1.0 + (-z_r).exp());
                    let g_r = (w_rank * sig / temp) / (p_bs as f32);
                    backward(&model, &ex.f0, &c0, g_r, &mut grads);
                    backward(&model, &ex.f1, &c1, -g_r, &mut grads);
                }
            }
            adam.update(&mut model, &anchor, &grads, 1.0, lr, l2_anchor);
        }

        let (vh, vmae, vacc) = eval_metrics(&model, &val_vals, &val_pairs);
        let is_best = if w_rank <= 0.0 {
            if vh < best_huber {
                best_huber = vh;
                true
            } else {
                false
            }
        } else if vacc > best_acc {
            best_acc = vacc;
            true
        } else {
            false
        };
        let mark = if is_best {
            model.save_to_file(out_model).expect("save best model");
            best_model_saved = true;
            " *BEST*"
        } else {
            ""
        };
        println!(
            "Epoch {:2}/{} ({:.1}s, lr={:.5}): val_huber={:.4} val_mae={:.4} pcs | val_pair_acc={:.2}%{}",
            ep, epochs, te.elapsed().as_secs_f64(), lr, vh, vmae, vacc, mark
        );
    }

    if !best_model_saved {
        model.save_to_file(out_model).expect("save final model");
    }
    let mut check_m = SpatialValueModel::load_from_file(out_model).expect("reload saved model");
    check_m.prepare_fast();
    println!(
        "Saved & verified {}: has_mlp={} active_h1={} active_h2={} fast_r_min_cp={}",
        out_model, check_m.has_mlp, check_m.active_h1, check_m.active_h2, check_m.fast_r_min_cp
    );
}
