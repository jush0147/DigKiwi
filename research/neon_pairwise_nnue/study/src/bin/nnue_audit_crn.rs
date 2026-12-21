//! Held-out CRN disagreement audit for `flux`, `nnue_single`, `nnue_val`, and `nnue_pair`.
//! Reads `results/dev_crn_200.json`, evaluates 1-ply afterstate preference differences
//! against paired CRN 20-lock dig differences, and saves `results/crn_audit_summary.json`.

use neon_pairwise_nnue::{predict_flux, CrnBoard, Geom, ResidualNnue};
use serde::Serialize;
use std::fs;

const BOOTSTRAP_N: usize = 10_000;

struct XorRng(u64);
impl XorRng {
    fn next_u64(&mut self) -> u64 {
        self.0 ^= self.0 << 13;
        self.0 ^= self.0 >> 7;
        self.0 ^= self.0 << 17;
        self.0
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

fn bootstrap_r_ci(xs: &[f64], ys: &[f64], seed: u64) -> (f64, f64) {
    let n = xs.len();
    let mut rng = XorRng(seed);
    let mut bx = Vec::with_capacity(n);
    let mut by = Vec::with_capacity(n);
    let mut rs = Vec::with_capacity(BOOTSTRAP_N);
    for _ in 0..BOOTSTRAP_N {
        bx.clear();
        by.clear();
        for _ in 0..n {
            let idx = (rng.next_u64() as usize) % n;
            bx.push(xs[idx]);
            by.push(ys[idx]);
        }
        rs.push(pearson(&bx, &by));
    }
    rs.sort_by(|a, b| a.partial_cmp(b).unwrap());
    let lo = rs[(BOOTSTRAP_N as f64 * 0.025) as usize];
    let hi = rs[(BOOTSTRAP_N as f64 * 0.975) as usize];
    (lo, hi)
}

#[derive(Serialize)]
struct ModelAudit {
    name: String,
    n_boards: usize,
    pearson_r: f64,
    pearson_ci95_lo: f64,
    pearson_ci95_hi: f64,
    sign_acc_all: f64,
    n_ge_025: usize,
    sign_acc_ge_025: f64,
    exp_dig_gain_vs_a1: f64,
    exp_dig_gain_vs_random: f64,
    picks_a2_frac: f64,
}

#[derive(Serialize)]
struct AuditSummary {
    n_boards: usize,
    mean_crn_diff_a1_minus_a2: f64,
    mean_abs_crn_diff: f64,
    mean_crn_se: f64,
    frac_a2_better: f64,
    models: Vec<ModelAudit>,
}

fn score_afterstate(
    geom: &Geom,
    model: Option<&ResidualNnue>,
    cap: u64,
    hand: u8,
    holes: &[u64; 4],
    dug: bool,
) -> f64 {
    let ev = match model {
        Some(m) => m.predict(cap, hand, holes, &geom.weights) as f64,
        None => predict_flux(cap, hand, holes, &geom.weights) as f64,
    };
    let extra = (50 * (cap >> 30).count_ones() + 5 * cap.count_ones()) as f64;
    ev + extra - 920.0 * (dug as i32 as f64)
}

fn audit_one(
    name: &str,
    geom: &Geom,
    model: Option<&ResidualNnue>,
    boards: &[CrnBoard],
    seed: u64,
) -> ModelAudit {
    let mut adv_preds = Vec::with_capacity(boards.len());
    let mut crn_diffs = Vec::with_capacity(boards.len());
    let mut sign_all_ok = 0usize;
    let mut sign_all_tot = 0usize;
    let mut sign_big_ok = 0usize;
    let mut sign_big_tot = 0usize;
    let mut gain_vs_a1 = 0.0f64;
    let mut gain_vs_rand = 0.0f64;
    let mut picks_a2 = 0usize;

    for b in boards {
        let c1 = score_afterstate(geom, model, b.cap1, b.hand1, &b.holes1, b.dug1);
        let c2 = score_afterstate(geom, model, b.cap2, b.hand2, &b.holes2, b.dug2);
        // Lower cost is better => positive adv_pred means model prefers a1 over a2.
        let adv = c2 - c1;
        let diff = b.crn_diff; // mean_digs_a1 - mean_digs_a2
        adv_preds.push(adv);
        crn_diffs.push(diff);
        if diff != 0.0 {
            sign_all_tot += 1;
            if (adv >= 0.0) == (diff > 0.0) {
                sign_all_ok += 1;
            }
        }
        if diff.abs() >= 0.25 {
            sign_big_tot += 1;
            if (adv >= 0.0) == (diff > 0.0) {
                sign_big_ok += 1;
            }
        }
        let chosen = if adv >= 0.0 { b.mean_digs_a1 } else { picks_a2 += 1; b.mean_digs_a2 };
        gain_vs_a1 += chosen - b.mean_digs_a1;
        gain_vs_rand += chosen - 0.5 * (b.mean_digs_a1 + b.mean_digs_a2);
    }

    let n = boards.len();
    let r = pearson(&adv_preds, &crn_diffs);
    let (lo, hi) = bootstrap_r_ci(&adv_preds, &crn_diffs, seed);

    ModelAudit {
        name: name.to_string(),
        n_boards: n,
        pearson_r: r,
        pearson_ci95_lo: lo,
        pearson_ci95_hi: hi,
        sign_acc_all: if sign_all_tot > 0 { sign_all_ok as f64 / sign_all_tot as f64 } else { 0.0 },
        n_ge_025: sign_big_tot,
        sign_acc_ge_025: if sign_big_tot > 0 { sign_big_ok as f64 / sign_big_tot as f64 } else { 0.0 },
        exp_dig_gain_vs_a1: gain_vs_a1 / n.max(1) as f64,
        exp_dig_gain_vs_random: gain_vs_rand / n.max(1) as f64,
        picks_a2_frac: picks_a2 as f64 / n.max(1) as f64,
    }
}

fn main() {
    let geom = Geom::new();
    let res_dir = "research/neon_pairwise_nnue/results";
    let mod_dir = "research/neon_pairwise_nnue/models";
    let txt = fs::read_to_string(format!("{res_dir}/dev_crn_200.json")).unwrap();
    let boards: Vec<CrnBoard> = serde_json::from_str(&txt).unwrap();

    let m_single = ResidualNnue::load(&format!("{mod_dir}/nnue_single.bin")).unwrap();
    let m_val = ResidualNnue::load(&format!("{mod_dir}/nnue_val.bin")).unwrap();
    let m_pair = ResidualNnue::load(&format!("{mod_dir}/nnue_pair.bin")).unwrap();

    let models = vec![
        audit_one("flux", &geom, None, &boards, 0x1001),
        audit_one("nnue_single", &geom, Some(&m_single), &boards, 0x1002),
        audit_one("nnue_val", &geom, Some(&m_val), &boards, 0x1003),
        audit_one("nnue_pair", &geom, Some(&m_pair), &boards, 0x1004),
    ];

    let n = boards.len().max(1) as f64;
    let summary = AuditSummary {
        n_boards: boards.len(),
        mean_crn_diff_a1_minus_a2: boards.iter().map(|b| b.crn_diff).sum::<f64>() / n,
        mean_abs_crn_diff: boards.iter().map(|b| b.crn_diff.abs()).sum::<f64>() / n,
        mean_crn_se: boards.iter().map(|b| b.crn_se).sum::<f64>() / n,
        frac_a2_better: boards.iter().filter(|b| b.crn_diff < 0.0).count() as f64 / n,
        models,
    };

    for m in &summary.models {
        eprintln!(
            "[audit] {:11} r={:+.4} [{:+.4}, {:+.4}] | sign_all={:.3} sign>=0.25={:.3} (n={}) | gain_vs_a1={:+.4} gain_vs_rand={:+.4}",
            m.name,
            m.pearson_r,
            m.pearson_ci95_lo,
            m.pearson_ci95_hi,
            m.sign_acc_all,
            m.sign_acc_ge_025,
            m.n_ge_025,
            m.exp_dig_gain_vs_a1,
            m.exp_dig_gain_vs_random
        );
    }

    let out_path = format!("{res_dir}/crn_audit_summary.json");
    fs::write(&out_path, serde_json::to_string_pretty(&summary).unwrap()).unwrap();
    eprintln!("[audit] saved {out_path}");
}
