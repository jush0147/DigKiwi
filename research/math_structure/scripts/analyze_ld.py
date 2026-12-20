#!/usr/bin/env python3
"""
Empirical Large-Deviations, Renewal Autocorrelation, and Saddlepoint Analysis
for DigKiwi 100L Cheese Race (Exp 4B-1 & 4B-2).
Pure Python standard library (zero external dependencies).
"""
import csv
import json
import math
import random
import statistics
from pathlib import Path

RESULTS_DIR = Path("research/math_structure/results")


def load_ld_csv(path: Path):
    by_strat = {}
    with path.open() as f:
        for r in csv.DictReader(f):
            if r["finished"] != "1":
                continue
            st = r["strategy"]
            by_strat.setdefault(st, []).append({
                "pieces": float(r["pieces"]),
                "o_locks": float(r["o_locks"]),
                "non_o_z": float(r["non_o_z"]),
                "nds": float(r["nds"]),
                "max_cap_h": float(r["max_cap_h"]),
                "cpu_ms": float(r["cpu_ms"]),
                "blocks": [float(r[f"b{k}"]) for k in range(10)],
            })
    return by_strat


def percentile(vals, q):
    s = sorted(vals)
    if not s:
        return 0.0
    idx = (len(s) - 1) * q / 100.0
    lo = math.floor(idx)
    hi = math.ceil(idx)
    if lo == hi:
        return s[lo]
    return s[lo] + (s[hi] - s[lo]) * (idx - lo)


def autocorr(blocks_2d, lag):
    a = []
    b = []
    for row in blocks_2d:
        a.extend(row[:-lag])
        b.extend(row[lag:])
    ma = sum(a) / len(a)
    mb = sum(b) / len(b)
    num = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    da = sum((x - ma) ** 2 for x in a)
    db = sum((y - mb) ** 2 for y in b)
    return num / (math.sqrt(da * db) + 1e-12)


def scgf_block(samples, theta, block_lines=10.0):
    from collections import Counter
    hist = Counter(samples)
    n = len(samples)
    z = [(th_x := theta * x) for x in hist]
    m = max(z)
    mean_exp = sum(c * math.exp(theta * x - m) for x, c in hist.items()) / n
    return (m + math.log(mean_exp)) / block_lines


def solve_saddlepoint(samples, target_alpha, R=100.0, block_lines=10.0):
    """
    Find theta < 0 solving Lambda_N'(theta) = target_alpha (pieces/line),
    using empirical `block_lines`-line MGF (histogram-accelerated).
    Returns Cramér bound exp(-R * I(alpha)) and Lugannani-Rice approximation for Pr(N_R <= R*alpha).
    """
    from collections import Counter
    hist = list(Counter(samples).items())
    n = len(samples)

    def d1_d2_lam(th):
        m = max(th * x for x, _ in hist)
        ws = 0.0
        s1 = 0.0
        w_vals = []
        for x, c in hist:
            w = c * math.exp(th * x - m)
            w_vals.append((x, w))
            ws += w
            s1 += w * x
        mu = s1 / ws
        s2 = sum(w * ((x - mu) ** 2) for x, w in w_vals)
        lam = (m + math.log(ws / n)) / block_lines
        return mu / block_lines, max(1e-12, s2 / (ws * block_lines)), lam

    lo, hi = -4.0, 0.5
    lo_v = d1_d2_lam(lo)[0]
    hi_v = d1_d2_lam(hi)[0]
    if target_alpha <= lo_v:
        th = lo
    elif target_alpha >= hi_v:
        th = hi
    else:
        for _ in range(70):
            mid = 0.5 * (lo + hi)
            if d1_d2_lam(mid)[0] < target_alpha:
                lo = mid
            else:
                hi = mid
        th = 0.5 * (lo + hi)

    _, kp2, lam = d1_d2_lam(th)
    I_alpha = th * target_alpha - lam
    cramer = math.exp(-R * I_alpha)

    w_lr = -math.sqrt(max(1e-18, 2.0 * R * I_alpha)) if th < 0 else math.sqrt(max(1e-18, 2.0 * R * I_alpha))
    u_lr = th * math.sqrt(R * kp2)
    Phi = 0.5 * (1.0 + math.erf(w_lr / math.sqrt(2.0)))
    phi = math.exp(-0.5 * w_lr * w_lr) / math.sqrt(2.0 * math.pi)
    lr = Phi + phi * (1.0 / w_lr - 1.0 / u_lr) if abs(w_lr) > 1e-4 and abs(u_lr) > 1e-4 else 0.5

    mu = statistics.fmean(samples) / block_lines
    sd = math.sqrt(statistics.variance(samples) / block_lines)
    z_norm = (target_alpha - mu) * math.sqrt(R) / sd
    norm_p = 0.5 * (1.0 + math.erf(z_norm / math.sqrt(2.0)))

    return {
        "theta_star": th,
        "beta_dig_star": -lam,
        "lambda_n": lam,
        "k_double_prime": kp2,
        "I_alpha": I_alpha,
        "cramer_ub": cramer,
        "lugannani_rice": max(0.0, lr),
        "gaussian_approx": norm_p,
    }


def main():
    p4_csv = RESULTS_DIR / "p4_ld_180g.csv"
    data = load_ld_csv(p4_csv)
    rng = random.Random(20261220)
    summary = {"strategies": {}}

    print(f"=== Empirical Large-Deviations & Renewal Analysis ({p4_csv.name}) ===")
    for strat, recs in sorted(data.items()):
        N_games = len(recs)
        pieces = [r["pieces"] for r in recs]
        B = [r["blocks"] for r in recs]
        mid_blocks = [x for row in B for x in row[:9]]
        end_block = [row[9] for row in B]
        all_blocks = [x for row in B for x in row]

        ac1 = autocorr(B, 1)
        ac2 = autocorr(B, 2)
        ac3 = autocorr(B, 3)

        game_var = statistics.variance(pieces)
        block_vars = [statistics.variance([row[k] for row in B]) for k in range(10)]
        sum_block_var = sum(block_vars)
        cov_inflation = game_var / max(1e-9, sum_block_var)

        sp_all = solve_saddlepoint(all_blocks, 1.61, R=100.0, block_lines=10.0)
        sp_mid = solve_saddlepoint(mid_blocks, 1.61, R=100.0, block_lines=10.0)
        sp_161_full = solve_saddlepoint(pieces, 1.61, R=100.0, block_lines=100.0)

        # 1000x game-level bootstrap CI for theta*, I(1.61), and Lugannani-Rice at 161 (block-renewal)
        boot_I = []
        boot_log10_lr = []
        boot_th = []
        for _ in range(1000):
            bs = []
            for _ in range(N_games):
                bs.extend(B[rng.randrange(N_games)])
            sp_b = solve_saddlepoint(bs, 1.61, R=100.0, block_lines=10.0)
            boot_I.append(sp_b["I_alpha"])
            boot_th.append(sp_b["theta_star"])
            boot_log10_lr.append(math.log10(max(1e-30, sp_b["lugannani_rice"])))
        i_ci = [percentile(boot_I, 2.5), percentile(boot_I, 97.5)]
        th_ci = [percentile(boot_th, 2.5), percentile(boot_th, 97.5)]
        lr_ci = [10 ** percentile(boot_log10_lr, 2.5), 10 ** percentile(boot_log10_lr, 97.5)]

        # Rate curve for alpha in [1.55, 1.60, 1.61, 1.65, 1.70, 1.75, 1.80, 1.85]
        curve = {}
        for a in [1.55, 1.60, 1.61, 1.65, 1.70, 1.75, 1.80, 1.85]:
            curve[f"{a:.2f}"] = solve_saddlepoint(all_blocks, a, R=100.0, block_lines=10.0)

        emp_175 = sum(1 for x in pieces if x <= 175) / N_games
        emp_180 = sum(1 for x in pieces if x <= 180) / N_games
        sp_175 = solve_saddlepoint(all_blocks, 1.75, R=100.0, block_lines=10.0)
        sp_180 = solve_saddlepoint(all_blocks, 1.80, R=100.0, block_lines=10.0)

        mean_p = statistics.fmean(pieces)
        sd_p = statistics.stdev(pieces)
        skew_p = sum(((x - mean_p) / sd_p) ** 3 for x in pieces) / N_games
        block_means = [statistics.fmean([row[k] for row in B]) for k in range(10)]
        block_sds = [statistics.stdev([row[k] for row in B]) for k in range(10)]

        print(f"\n[{strat.upper()}] N={N_games} | mean={mean_p:.2f} sd={sd_p:.2f} skew={skew_p:+.3f} min={min(pieces):.0f}")
        print(f"  Block means (b0..b9): {[round(m, 2) for m in block_means]}")
        print(f"  Stationarity: mid b0..b8 mean={statistics.fmean(mid_blocks):.3f} (sd={statistics.stdev(mid_blocks):.3f}) vs endgame b9 mean={statistics.fmean(end_block):.3f} (sd={statistics.stdev(end_block):.3f})")
        print(f"  Autocorr: lag1={ac1:+.4f}, lag2={ac2:+.4f}, lag3={ac3:+.4f} | Var inflation (game/sum_blocks)={cov_inflation:.3f}")
        print(f"  Calibration <=180: empirical={emp_180:.4f} vs LR={sp_180['lugannani_rice']:.4f} vs Gauss={sp_180['gaussian_approx']:.4f}")
        print(f"  Calibration <=175: empirical={emp_175:.4f} vs LR={sp_175['lugannani_rice']:.4f} vs Gauss={sp_175['gaussian_approx']:.4f}")
        print(f"  Target <=161 (block-renewal): theta*={sp_all['theta_star']:+.4f} CI{[round(x,4) for x in th_ci]}, beta_dig*={sp_all['beta_dig_star']:+.4f}")
        print(f"    I(1.61)={sp_all['I_alpha']:.5f} CI{[round(x,5) for x in i_ci]} | Cramér={sp_all['cramer_ub']:.3e} | LR={sp_all['lugannani_rice']:.3e} CI[{lr_ci[0]:.2e}, {lr_ci[1]:.2e}] | Gauss={sp_all['gaussian_approx']:.3e}")
        print(f"  Target <=161 (full-game MGF): theta*={sp_161_full['theta_star']:+.4f}, I(1.61)={sp_161_full['I_alpha']:.5f}, LR={sp_161_full['lugannani_rice']:.3e}")

        summary["strategies"][strat] = {
            "n_games": N_games,
            "mean": mean_p,
            "sd": sd_p,
            "skew": skew_p,
            "min": min(pieces),
            "max": max(pieces),
            "p5": percentile(pieces, 5),
            "p10": percentile(pieces, 10),
            "median": statistics.median(pieces),
            "mean_o_locks": statistics.fmean([r["o_locks"] for r in recs]),
            "mean_non_o_z": statistics.fmean([r["non_o_z"] for r in recs]),
            "mean_nds": statistics.fmean([r["nds"] for r in recs]),
            "mean_max_cap_h": statistics.fmean([r["max_cap_h"] for r in recs]),
            "mean_cpu_ms": statistics.fmean([r["cpu_ms"] for r in recs]),
            "block_means": block_means,
            "block_sds": block_sds,
            "mid_mean": statistics.fmean(mid_blocks),
            "end_mean": statistics.fmean(end_block),
            "autocorr": {"lag1": ac1, "lag2": ac2, "lag3": ac3},
            "var_inflation_ratio": cov_inflation,
            "calibration": {
                "le_180_emp": emp_180,
                "le_180_lr": sp_180["lugannani_rice"],
                "le_180_gauss": sp_180["gaussian_approx"],
                "le_175_emp": emp_175,
                "le_175_lr": sp_175["lugannani_rice"],
                "le_175_gauss": sp_175["gaussian_approx"],
            },
            "saddlepoint_161_blocks": sp_all,
            "saddlepoint_161_mid_only": sp_mid,
            "saddlepoint_161_full_game": sp_161_full,
            "bootstrap_161": {
                "theta_ci95": th_ci,
                "I_ci95": i_ci,
                "lr_ci95": lr_ci,
            },
            "rate_curve": curve,
        }

    # Summarize Exp 4B-2 if present
    adapt_csv = RESULTS_DIR / "p4_adaptive_100g.csv"
    if not adapt_csv.exists():
        adapt_csv = RESULTS_DIR / "p4_adaptive_200g.csv"
    if adapt_csv.exists():
        adapt = {}
        with adapt_csv.open() as f:
            for r in csv.DictReader(f):
                if r["finished"] != "1":
                    continue
                adapt.setdefault(r["mode"], []).append((int(r["seed_idx"]), float(r["pieces"])))
        print(f"\n=== Exp 4B-2: Dynamic Adaptive-Tilt Summary ({adapt_csv.name}) ===")
        adapt_sum = {}
        base_map = dict(adapt.get("neutral_0.0", []))
        for m, pairs in sorted(adapt.items()):
            a = [v for _, v in pairs]
            mu = statistics.fmean(a)
            sd = statistics.stdev(a)
            skew = sum(((x - mu) / sd) ** 3 for x in a) / len(a)
            sp = solve_saddlepoint(a, 1.61, R=100.0, block_lines=100.0)
            diffs = [v - base_map[idx] for idx, v in pairs if idx in base_map]
            dm = statistics.fmean(diffs) if diffs else 0.0
            dci = 1.96 * statistics.stdev(diffs) / math.sqrt(len(diffs)) if len(diffs) > 1 else 0.0
            hit175 = sum(1 for x in a if x <= 175)
            hit178 = sum(1 for x in a if x <= 178)
            print(f"  {m:12}: n={len(a)} mean={mu:.2f} (Δ={dm:+.2f}±{dci:.2f}) sd={sd:.2f} skew={skew:+.2f} min={min(a):.0f} <=175:{hit175} <=178:{hit178} LR161={sp['lugannani_rice']:.2e}")
            adapt_sum[m] = {
                "n": len(a),
                "mean": mu,
                "delta_vs_neutral": dm,
                "ci95": dci,
                "sd": sd,
                "skew": skew,
                "min": min(a),
                "max": max(a),
                "p5": percentile(a, 5),
                "p10": percentile(a, 10),
                "median": statistics.median(a),
                "hit_175": hit175,
                "hit_178": hit178,
                "I_161_game": sp["I_alpha"],
                "cramer_161_game": sp["cramer_ub"],
                "lr_161_game": sp["lugannani_rice"],
            }
        summary["exp_4b2_adaptive_tilt"] = adapt_sum

    out_path = RESULTS_DIR / "p4_ld_analysis.json"
    out_path.write_text(json.dumps(summary, indent=2))
    print(f"\nSaved {out_path}")


if __name__ == "__main__":
    main()
