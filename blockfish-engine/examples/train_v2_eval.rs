//! Exact Sparse Ridge Regression (Conjugate Gradient) trainer for V2 Leaf Evaluator.
//! Trains regularized residual weights delta[0..8192] on top of stock `flux.txt`
//! using wide_v2 + kite 100L trajectories, and evaluates on held-out wide_v2 games.
use blockfish::ai::v2_eval::{emit_all_v2_features, V2_ORIG_SIZE, V2_TOTAL_SIZE};
use std::{
    fs::File,
    io::{BufRead, BufReader, BufWriter, Write},
};

struct Row {
    seed: u64,
    policy: u8,
    rem: u16,
    g: u8,
    stock_pred: f64,
    rem_locks: f64,
    dig12: f64,
    pred12: f64,
    dig16: f64,
    pred16: f64,
    feats: Vec<u16>,
    y: f64,
    weight: f64,
}

fn load_csv(path: &str, rows: &mut Vec<Row>) {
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
        // Steady-state midgame filter (away from rem <= 12 endgame).
        if rem < 16 || g < 3 {
            continue;
        }
        let cap: u64 = p[5].parse().unwrap();
        let hand: u8 = p[6].parse().unwrap();
        let h0: u8 = p[8].parse().unwrap();
        let h1: u8 = p[9].parse().unwrap();
        let h2: u8 = p[10].parse().unwrap();
        let h3: u8 = p[11].parse().unwrap();
        let stock_pred: f64 = p[13].parse().unwrap();
        let rem_locks: f64 = p[14].parse().unwrap();
        let dig12: f64 = p[15].parse().unwrap();
        let pred12: f64 = p[16].parse().unwrap();
        let dig16: f64 = p[17].parse().unwrap();
        let pred16: f64 = p[18].parse().unwrap();

        let mut h = [0u64; 4];
        for (idx, &col) in [h0, h1, h2, h3].iter().enumerate() {
            if col < 10 {
                h[idx] = 1u64 << col;
            }
        }
        let mut feats = Vec::with_capacity(32);
        let _ = emit_all_v2_features(cap, hand, &h, |idx| feats.push(idx as u16));
        rows.push(Row {
            seed,
            policy,
            rem,
            g,
            stock_pred,
            rem_locks,
            dig12,
            pred12,
            dig16,
            pred16,
            feats,
            y: 0.0,
            weight: 1.0,
        });
    }
}

/// Exact Conjugate Gradient solver for:
///   min_w sum_i weight_i * (x_i . w - y_i)^2 + lambda * ||w||^2
/// where `active_mask(idx)` restricts which feature indices are allowed to be nonzero.
fn solve_ridge_cg(
    train: &[&Row],
    lambda: f64,
    active_lo: usize,
    active_hi: usize,
    max_iter: usize,
) -> Vec<f64> {
    let n = V2_TOTAL_SIZE;
    let mut b = vec![0.0f64; n];
    for r in train {
        let wy = r.weight * r.y;
        for &fi in &r.feats {
            let idx = fi as usize;
            if idx >= active_lo && idx < active_hi {
                b[idx] += wy;
            }
        }
    }
    let apply_a = |v: &[f64], out: &mut [f64]| {
        for j in 0..n {
            out[j] = if j >= active_lo && j < active_hi {
                lambda * v[j]
            } else {
                0.0
            };
        }
        for r in train {
            let mut dot = 0.0f64;
            for &fi in &r.feats {
                let idx = fi as usize;
                if idx >= active_lo && idx < active_hi {
                    dot += v[idx];
                }
            }
            let wd = r.weight * dot;
            for &fi in &r.feats {
                let idx = fi as usize;
                if idx >= active_lo && idx < active_hi {
                    out[idx] += wd;
                }
            }
        }
    };

    let mut w = vec![0.0f64; n];
    let mut r = b.clone();
    let mut p = r.clone();
    let mut ap = vec![0.0f64; n];
    let mut rsold: f64 = r.iter().map(|x| x * x).sum();

    for _ in 0..max_iter {
        if rsold < 1e-6 {
            break;
        }
        apply_a(&p, &mut ap);
        let pap: f64 = p.iter().zip(ap.iter()).map(|(a, b)| a * b).sum();
        if pap <= 1e-12 {
            break;
        }
        let alpha = rsold / pap;
        for j in active_lo..active_hi {
            w[j] += alpha * p[j];
            r[j] -= alpha * ap[j];
        }
        let rsnew: f64 = r.iter().map(|x| x * x).sum();
        let beta = rsnew / rsold;
        for j in active_lo..active_hi {
            p[j] = r[j] + beta * p[j];
        }
        rsold = rsnew;
    }
    w
}

fn eval_model(val: &[&Row], w: &[f64]) -> (f64, f64, f64) {
    // Returns (mse_vs_full_target, r2_vs_full_target, rmse_delta)
    let mut sum_t = 0.0;
    for r in val {
        sum_t += r.stock_pred + r.y;
    }
    let mean_t = sum_t / val.len() as f64;
    let mut ss_tot = 0.0;
    let mut ss_res = 0.0;
    for r in val {
        let mut d = 0.0;
        for &fi in &r.feats {
            d += w[fi as usize];
        }
        let pred = r.stock_pred + d;
        let target = r.stock_pred + r.y;
        ss_tot += (target - mean_t).powi(2);
        ss_res += (target - pred).powi(2);
    }
    let mse = ss_res / val.len() as f64;
    let r2 = 1.0 - ss_res / ss_tot;
    (mse, r2, mse.sqrt())
}

fn save_weights(path: &str, w: &[f64]) {
    let mut f = BufWriter::new(File::create(path).expect("create weights"));
    for &v in w {
        let q = v.round().clamp(-1500.0, 1500.0) as i16;
        writeln!(f, "{}", q).unwrap();
    }
    f.flush().unwrap();
}

fn main() {
    let mut rows = Vec::with_capacity(140_000);
    load_csv("/tmp/kite_512.csv", &mut rows);
    load_csv("/tmp/wide_v2_160.csv", &mut rows);
    println!("Loaded {} steady-state rows (rem>=16, g>=3)", rows.len());

    // Compute empirical steady-state dig rate per policy over 12-lock and 16-lock windows.
    for pol in [0u8, 1u8] {
        let sub: Vec<&Row> = rows.iter().filter(|r| r.policy == pol).collect();
        if sub.is_empty() {
            continue;
        }
        let d12 = sub.iter().map(|r| r.dig12).sum::<f64>() / sub.len() as f64;
        let d16 = sub.iter().map(|r| r.dig16).sum::<f64>() / sub.len() as f64;
        let mu = sub.iter().map(|r| r.rem_locks / r.rem as f64).sum::<f64>() / sub.len() as f64;
        let sp = sub.iter().map(|r| r.stock_pred).sum::<f64>() / sub.len() as f64;
        println!(
            "Policy {}: n={}, mean_dig12={:.4} (rho12={:.5}), mean_dig16={:.4} (rho16={:.5}), mean_locks/rem={:.4}, mean_stock_pred={:.1}",
            if pol == 0 { "wide_v2" } else { "kite" },
            sub.len(),
            d12,
            d12 / 12.0,
            d16,
            d16 / 16.0,
            mu,
            sp
        );
    }

    // Compute per-policy steady-state dig rates for TD-16 target:
    //   target = 1000 * (mean_dig16 - dig16) + pred16
    //   residual y = target - stock_pred
    // Center residual y per policy so delta(s) has mean 0 (no constant bias shift).
    let mut mean_dig16 = [0.0f64; 2];
    let mut cnt_pol = [0usize; 2];
    for r in &rows {
        mean_dig16[r.policy as usize] += r.dig16;
        cnt_pol[r.policy as usize] += 1;
    }
    for p in 0..2 {
        if cnt_pol[p] > 0 {
            mean_dig16[p] /= cnt_pol[p] as f64;
        }
    }
    for r in &mut rows {
        let md = mean_dig16[r.policy as usize];
        let target = 1000.0 * (md - r.dig16) + r.pred16;
        r.y = target - r.stock_pred;
        // Weight wide_v2 rows 3x vs kite rows 1x so model prioritizes wide_v2 distribution
        // while still learning safe regularizers on broader kite states.
        r.weight = if r.policy == 0 { 3.0 } else { 1.0 };
    }

    // Remove global mean of residual y on train so delta doesn't shift absolute level.
    let (train_idx, val_idx): (Vec<usize>, Vec<usize>) = (0..rows.len()).partition(|&i| {
        let r = &rows[i];
        !(r.policy == 0 && r.seed >= 10129)
    });
    let mut w_sum = 0.0;
    let mut wy_sum = 0.0;
    for &i in &train_idx {
        w_sum += rows[i].weight;
        wy_sum += rows[i].weight * rows[i].y;
    }
    let y_shift = wy_sum / w_sum;
    for r in &mut rows {
        r.y -= y_shift;
    }

    let train: Vec<&Row> = train_idx.iter().map(|&i| &rows[i]).collect();
    let val: Vec<&Row> = val_idx.iter().map(|&i| &rows[i]).collect();
    println!(
        "Split: train={} rows, val={} rows (32 unseen wide_v2 games), y_shift={:+.2}",
        train.len(),
        val.len(),
        y_shift
    );

    let zero_w = vec![0.0f64; V2_TOTAL_SIZE];
    let (base_mse, base_r2, base_rmse) = eval_model(&val, &zero_w);
    println!(
        "\n[Baseline Stock flux.txt]  Val RMSE={:.2}, R^2={:.5}, MSE={:.1}",
        base_rmse, base_r2, base_mse
    );

    // Also evaluate stock + TD16 vs MC full-game remaining locks on Val!
    let eval_mc_r2 = |w: &[f64]| -> f64 {
        let mu = val.iter().map(|r| r.rem_locks / r.rem as f64).sum::<f64>() / val.len() as f64;
        let targets: Vec<f64> = val
            .iter()
            .map(|r| (1000.0 / mu) * (r.rem_locks - mu * r.rem as f64))
            .collect();
        let preds: Vec<f64> = val
            .iter()
            .map(|r| {
                let mut d = 0.0;
                for &fi in &r.feats {
                    d += w[fi as usize];
                }
                r.stock_pred + d
            })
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
        let corr = cov / (vt * vp).sqrt();
        corr * corr
    };
    println!(
        "[Baseline Stock flux.txt]  Val MC-RemLocks R^2 (corr^2) = {:.5}",
        eval_mc_r2(&zero_w)
    );

    println!("\n--- Retuned flux.txt only [0..4096) ---");
    let mut best_orig_mse = f64::MAX;
    let mut best_orig_w = zero_w.clone();
    for &lam in &[100.0, 300.0, 1000.0, 3000.0] {
        let w = solve_ridge_cg(&train, lam, 0, V2_ORIG_SIZE, 60);
        let (mse, r2, rmse) = eval_model(&val, &w);
        let mc_r2 = eval_mc_r2(&w);
        println!(
            "  orig-only lam={:6.0}: Val TD16 RMSE={:.2}, R^2={:.5} ({:+.5}), MC R^2={:.5}",
            lam,
            rmse,
            r2,
            r2 - base_r2,
            mc_r2
        );
        if mse < best_orig_mse {
            best_orig_mse = mse;
            best_orig_w = w;
        }
    }
    save_weights("/tmp/v2_eval_orig.txt", &best_orig_w);

    println!("\n--- Extra structural features only [4096..8192) ---");
    for &lam in &[100.0, 300.0, 1000.0, 3000.0] {
        let w = solve_ridge_cg(&train, lam, V2_ORIG_SIZE, V2_TOTAL_SIZE, 60);
        let (_mse, r2, rmse) = eval_model(&val, &w);
        let mc_r2 = eval_mc_r2(&w);
        println!(
            "  extra-only lam={:5.0}: Val TD16 RMSE={:.2}, R^2={:.5} ({:+.5}), MC R^2={:.5}",
            lam,
            rmse,
            r2,
            r2 - base_r2,
            mc_r2
        );
        if (lam - 300.0).abs() < 1.0 {
            save_weights("/tmp/v2_eval_extra.txt", &w);
        }
    }

    println!("\n--- Full V2Eval residual [0..8192) ---");
    let mut best_full_mse = f64::MAX;
    let mut best_full_w = zero_w.clone();
    let mut best_lam = 0.0;
    for &lam in &[100.0, 300.0, 1000.0, 3000.0, 10000.0] {
        let w = solve_ridge_cg(&train, lam, 0, V2_TOTAL_SIZE, 80);
        let (mse, r2, rmse) = eval_model(&val, &w);
        let mc_r2 = eval_mc_r2(&w);
        let max_abs = w.iter().map(|x| x.abs()).fold(0.0f64, f64::max);
        println!(
            "  full-v2   lam={:6.0}: Val TD16 RMSE={:.2}, R^2={:.5} ({:+.5}), MC R^2={:.5}, max|w|={:.1}",
            lam,
            rmse,
            r2,
            r2 - base_r2,
            mc_r2,
            max_abs
        );
        if (lam - 1000.0).abs() < 1.0 {
            save_weights("/tmp/v2_eval_full_1000.txt", &w);
        }
        if mse < best_full_mse {
            best_full_mse = mse;
            best_full_w = w;
            best_lam = lam;
        }
    }
    save_weights("/tmp/v2_eval_full.txt", &best_full_w);
    println!(
        "\nSaved best full V2Eval (lam={:.0}) -> /tmp/v2_eval_full.txt and orig-only -> /tmp/v2_eval_orig.txt",
        best_lam
    );
}
