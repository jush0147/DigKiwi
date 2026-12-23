//! Fast offline diagnostic on 107k steady-state rows (/tmp/kite_512.csv + /tmp/wide_v2_160.csv):
//! 1. Measures stock `flux.txt`, Opus #109 `narrow` (f32 & Q14), and `narrow` without the 4 giant tables.
//! 2. Checks if training a residual directly on `target - (stock + narrow)` with V2 extra features
//!    has meaningful remaining linear signal on held-out wide_v2 games.
use blockfish::ai::v3_eval::{emit_v2_extra, NarrowWeights, V2_EXTRA_SIZE};
use std::{
    fs::File,
    io::{BufRead, BufReader},
};

struct Row {
    seed: u64,
    policy: u8,
    rem: u16,
    cap: u64,
    hand: u8,
    bag: u8,
    h: [u64; 4],
    stock_pred: f64,
    narrow_pred: f64,
    rem_locks: f64,
    dig16: f64,
    pred16: f64,
    extra_feats: Vec<u16>,
}

fn load_csv(path: &str, narrow: &NarrowWeights, rows: &mut Vec<Row>) {
    let f = File::open(path).unwrap_or_else(|e| panic!("open {}: {}", path, e));
    let reader = BufReader::new(f);
    for (li, line) in reader.lines().enumerate() {
        let line = line.unwrap();
        if li == 0 || line.is_empty() {
            continue;
        }
        let p: Vec<&str> = line.split(',').collect();
        if p.len() < 19 {
            continue;
        }
        let seed: u64 = p[0].parse().unwrap();
        let policy: u8 = p[1].parse().unwrap();
        let rem: u16 = p[3].parse().unwrap();
        let g: u8 = p[4].parse().unwrap();
        if rem < 16 || g < 3 {
            continue;
        }
        let cap: u64 = p[5].parse().unwrap();
        let hand: u8 = p[6].parse().unwrap();
        let h0: u8 = p[8].parse().unwrap();
        let h1: u8 = p[9].parse().unwrap();
        let h2: u8 = p[10].parse().unwrap();
        let h3: u8 = p[11].parse().unwrap();
        let bag: u8 = p[12].parse().unwrap();
        let stock_pred: f64 = p[13].parse().unwrap();
        let rem_locks: f64 = p[14].parse().unwrap();
        let dig16: f64 = p[17].parse().unwrap();
        let pred16: f64 = p[18].parse().unwrap();

        let mut h = [0u64; 4];
        for (idx, &col) in [h0, h1, h2, h3].iter().enumerate() {
            if col < 10 {
                h[idx] = 1u64 << col;
            }
        }
        let narrow_pred = narrow.eval_milli(cap, hand, bag, &h, rem as usize, 10, 100) as f64;
        let mut extra_feats = Vec::with_capacity(20);
        emit_v2_extra(cap, hand, &h, |idx| extra_feats.push(idx as u16));
        rows.push(Row {
            seed,
            policy,
            rem,
            cap,
            hand,
            bag,
            h,
            stock_pred,
            narrow_pred,
            rem_locks,
            dig16,
            pred16,
            extra_feats,
        });
    }
}

fn mc_r2(val: &[&Row], preds: &[f64]) -> f64 {
    let mu = val.iter().map(|r| r.rem_locks / r.rem as f64).sum::<f64>() / val.len() as f64;
    let targets: Vec<f64> = val
        .iter()
        .map(|r| (1000.0 / mu) * (r.rem_locks - mu * r.rem as f64))
        .collect();
    let mt = targets.iter().sum::<f64>() / targets.len() as f64;
    let mp = preds.iter().sum::<f64>() / preds.len() as f64;
    let mut cov = 0.0;
    let mut vt = 0.0;
    let mut vp = 0.0;
    for (t, p) in targets.iter().zip(preds.iter()) {
        cov += (t - mt) * (p - mp);
        vt += (t - mt).powi(2);
        vp += (p - mp).powi(2);
    }
    let c = cov / (vt * vp).sqrt();
    c * c
}

fn td16_r2(val: &[&Row], preds: &[f64], mean_dig16: f64) -> (f64, f64) {
    let targets: Vec<f64> = val
        .iter()
        .map(|r| 1000.0 * (mean_dig16 - r.dig16) + r.pred16)
        .collect();
    let mt = targets.iter().sum::<f64>() / targets.len() as f64;
    let mp = preds.iter().sum::<f64>() / preds.len() as f64;
    let mut ss_tot = 0.0;
    let mut ss_res = 0.0;
    for (t, p) in targets.iter().zip(preds.iter()) {
        ss_tot += (t - mt).powi(2);
        ss_res += ((t - mt) - (p - mp)).powi(2);
    }
    ((ss_res / val.len() as f64).sqrt(), 1.0 - ss_res / ss_tot)
}

fn main() {
    let narrow_q14 = NarrowWeights::load_q14("/tmp/opus_leaf/narrow.bin");
    let narrow_f32 = NarrowWeights::load_f32("/tmp/opus_leaf/narrow.bin");
    let mut rows = Vec::with_capacity(110_000);
    load_csv("/tmp/kite_512.csv", &narrow_q14, &mut rows);
    load_csv("/tmp/wide_v2_160.csv", &narrow_q14, &mut rows);

    let (train, val): (Vec<&Row>, Vec<&Row>) = rows
        .iter()
        .partition(|r| !(r.policy == 0 && r.seed >= 10129));
    let mean_dig16_v2 =
        val.iter().map(|r| r.dig16).sum::<f64>() / val.len() as f64;

    // Check Q14 vs f32 max absolute diff on val!
    let mut max_q14_diff = 0i32;
    let mut sum_abs_diff = 0i64;
    for r in &val {
        let a = narrow_q14.eval_milli(r.cap, r.hand, r.bag, &r.h, r.rem as usize, 10, 100);
        let b = narrow_f32.eval_milli(r.cap, r.hand, r.bag, &r.h, r.rem as usize, 10, 100);
        let d = (a - b).abs();
        if d > max_q14_diff {
            max_q14_diff = d;
        }
        sum_abs_diff += d as i64;
    }
    println!(
        "Q14 vs F32 on {} val states: mean |diff|={:.3} milli-rows, max |diff|={} milli-rows",
        val.len(),
        sum_abs_diff as f64 / val.len() as f64,
        max_q14_diff
    );

    let p_stock: Vec<f64> = val.iter().map(|r| r.stock_pred).collect();
    let p_narrow: Vec<f64> = val.iter().map(|r| r.stock_pred + r.narrow_pred).collect();
    let (rmse_s, r2_s) = td16_r2(&val, &p_stock, mean_dig16_v2);
    let (rmse_n, r2_n) = td16_r2(&val, &p_narrow, mean_dig16_v2);
    println!(
        "Stock  flux.txt : Val TD16 centered RMSE={:.2}, R^2={:.5}, MC R^2={:.5}",
        rmse_s,
        r2_s,
        mc_r2(&val, &p_stock)
    );
    println!(
        "Opus #109 narrow: Val TD16 centered RMSE={:.2}, R^2={:.5}, MC R^2={:.5}",
        rmse_n,
        r2_n,
        mc_r2(&val, &p_narrow)
    );

    // Build a narrow table with the 4 giant 95%-zero tables (indices 6,7,8,9: 5x3_h0..2 & 4x4_x7) zeroed out!
    let bytes = std::fs::read("/tmp/opus_leaf/narrow.bin").unwrap();
    let mut compact_w = Vec::with_capacity(bytes.len() / 4);
    let win = 1usize << 15;
    let giant_start = 6 * 1024 * 11;
    let giant_end = giant_start + 3 * win * 11 + (7 << 16);
    for (idx, c) in bytes.chunks_exact(4).enumerate() {
        let f = if idx >= giant_start && idx < giant_end {
            0.0f32
        } else {
            f32::from_le_bytes([c[0], c[1], c[2], c[3]])
        };
        compact_w.push((f * 16384.0).round().clamp(-32767.0, 32767.0) as i16);
    }
    let narrow_compact = NarrowWeights::Q14(compact_w);
    let p_compact: Vec<f64> = val
        .iter()
        .map(|r| {
            r.stock_pred
                + narrow_compact.eval_milli(r.cap, r.hand, r.bag, &r.h, r.rem as usize, 10, 100)
                    as f64
        })
        .collect();
    let (rmse_c, r2_c) = td16_r2(&val, &p_compact, mean_dig16_v2);
    println!(
        "Compact-20 (658K): Val TD16 centered RMSE={:.2}, R^2={:.5}, MC R^2={:.5}",
        rmse_c,
        r2_c,
        mc_r2(&val, &p_compact)
    );

    // Train V3 residual directly on `target - (stock + narrow)` using V2 extra features!
    let mut mean_dig16 = [0.0f64; 2];
    let mut cnt = [0usize; 2];
    for r in &rows {
        mean_dig16[r.policy as usize] += r.dig16;
        cnt[r.policy as usize] += 1;
    }
    for p in 0..2 {
        mean_dig16[p] /= cnt[p].max(1) as f64;
    }
    let ys: Vec<f64> = train
        .iter()
        .map(|r| {
            let t = 1000.0 * (mean_dig16[r.policy as usize] - r.dig16) + r.pred16;
            t - (r.stock_pred + r.narrow_pred)
        })
        .collect();
    let mean_y = ys.iter().sum::<f64>() / ys.len() as f64;
    let ys: Vec<f64> = ys.into_iter().map(|y| y - mean_y).collect();

    // CG Ridge on extra features [0..4096)
    for &lam in &[300.0, 1000.0, 3000.0] {
        let mut b = vec![0.0f64; V2_EXTRA_SIZE];
        for (r, &y) in train.iter().zip(ys.iter()) {
            let wt = if r.policy == 0 { 3.0 } else { 1.0 };
            for &fi in &r.extra_feats {
                b[fi as usize] += wt * y;
            }
        }
        let mut w = vec![0.0f64; V2_EXTRA_SIZE];
        let mut res = b.clone();
        let mut p = res.clone();
        let mut ap = vec![0.0f64; V2_EXTRA_SIZE];
        let mut rsold: f64 = res.iter().map(|x| x * x).sum();
        for _ in 0..50 {
            if rsold < 1e-6 {
                break;
            }
            for j in 0..V2_EXTRA_SIZE {
                ap[j] = lam * p[j];
            }
            for r in &train {
                let wt = if r.policy == 0 { 3.0 } else { 1.0 };
                let mut dot = 0.0;
                for &fi in &r.extra_feats {
                    dot += p[fi as usize];
                }
                let wd = wt * dot;
                for &fi in &r.extra_feats {
                    ap[fi as usize] += wd;
                }
            }
            let pap: f64 = p.iter().zip(ap.iter()).map(|(a, b)| a * b).sum();
            let alpha = rsold / pap;
            for j in 0..V2_EXTRA_SIZE {
                w[j] += alpha * p[j];
                res[j] -= alpha * ap[j];
            }
            let rsnew: f64 = res.iter().map(|x| x * x).sum();
            let beta = rsnew / rsold;
            for j in 0..V2_EXTRA_SIZE {
                p[j] = res[j] + beta * p[j];
            }
            rsold = rsnew;
        }
        let p_v3: Vec<f64> = val
            .iter()
            .map(|r| {
                let mut d = 0.0;
                for &fi in &r.extra_feats {
                    d += w[fi as usize];
                }
                r.stock_pred + r.narrow_pred + d
            })
            .collect();
        let (rmse_3, r2_3) = td16_r2(&val, &p_v3, mean_dig16_v2);
        println!(
            "narrow + V3_res(lam={:4.0}): Val TD16 centered RMSE={:.2}, R^2={:.5}, MC R^2={:.5}",
            lam,
            rmse_3,
            r2_3,
            mc_r2(&val, &p_v3)
        );
    }
}
