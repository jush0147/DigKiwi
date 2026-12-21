#!/usr/bin/env python3
"""Pure-stdlib analysis script for blind_128g.csv (5 paired modes x 128 seeds = 640 games)."""
import csv
import json
import math
import random
import statistics
from collections import defaultdict

CSV_PATH = "research/neon_pairwise_nnue/results/blind_128g.csv"
OUT_PATH = "research/neon_pairwise_nnue/results/blind_128g_analysis.json"
BOOT_N = 10_000
MODES = ["bag_flux", "bag_nnue_single", "bag_nnue_pair", "pimc_flux", "pimc_nnue_pair"]


def quantile(sorted_vals, q):
    n = len(sorted_vals)
    if n == 0:
        return 0.0
    pos = (n - 1) * q
    lo = int(math.floor(pos))
    hi = min(lo + 1, n - 1)
    frac = pos - lo
    return sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac


def skewness(vals):
    n = len(vals)
    if n < 3:
        return 0.0
    m = statistics.fmean(vals)
    sd = statistics.stdev(vals)
    if sd == 0.0:
        return 0.0
    return sum(((x - m) / sd) ** 3 for x in vals) * n / ((n - 1) * (n - 2))


def cvar_left(sorted_vals, frac=0.05):
    k = max(1, int(math.ceil(len(sorted_vals) * frac)))
    return statistics.fmean(sorted_vals[:k])


def paired_bootstrap_ci(diffs, seed=20261221):
    rng = random.Random(seed)
    n = len(diffs)
    means = []
    for _ in range(BOOT_N):
        s = 0.0
        for _ in range(n):
            s += diffs[rng.randrange(n)]
        means.append(s / n)
    means.sort()
    return quantile(means, 0.025), quantile(means, 0.975)


def paired_sign_stats(diffs):
    wins = sum(1 for d in diffs if d < 0)
    ties = sum(1 for d in diffs if d == 0)
    losses = sum(1 for d in diffs if d > 0)
    return wins, ties, losses


def main():
    by_mode = defaultdict(dict)
    with open(CSV_PATH) as f:
        for row in csv.DictReader(f):
            si = int(row["seed_idx"])
            mode = row["mode"]
            by_mode[mode][si] = {
                "pieces": int(row["pieces"]),
                "finished": int(row["finished"]),
                "top_out": int(row["top_out"]),
                "o_locks": int(row["o_locks"]),
                "non_o_z": int(row["non_o_z"]),
                "max_cap_h": int(row["max_cap_h"]),
                "cpu_ms": int(row["cpu_ms"]),
                "p50_us": int(row["p50_us"]),
                "p95_us": int(row["p95_us"]),
                "p99_us": int(row["p99_us"]),
            }

    mode_stats = {}
    for m in MODES:
        rows = [by_mode[m][i] for i in sorted(by_mode[m])]
        n = len(rows)
        pcs = [r["pieces"] for r in rows]
        pcs_s = sorted(pcs)
        p50s = sorted(r["p50_us"] for r in rows)
        p95s = sorted(r["p95_us"] for r in rows)
        p99s = sorted(r["p99_us"] for r in rows)
        mode_stats[m] = {
            "n": n,
            "finished": sum(r["finished"] for r in rows),
            "top_out": sum(r["top_out"] for r in rows),
            "mean": statistics.fmean(pcs),
            "sd": statistics.stdev(pcs),
            "skew": skewness(pcs),
            "min": pcs_s[0],
            "p5": quantile(pcs_s, 0.05),
            "p10": quantile(pcs_s, 0.10),
            "median": quantile(pcs_s, 0.50),
            "p90": quantile(pcs_s, 0.90),
            "max": pcs_s[-1],
            "cvar5_left": cvar_left(pcs_s, 0.05),
            "hit_175": sum(1 for x in pcs if x <= 175),
            "hit_178": sum(1 for x in pcs if x <= 178),
            "hit_180": sum(1 for x in pcs if x <= 180),
            "mean_o_locks": statistics.fmean(r["o_locks"] for r in rows),
            "mean_non_o_z": statistics.fmean(r["non_o_z"] for r in rows),
            "max_cap_h_ever": max(r["max_cap_h"] for r in rows),
            "mean_cpu_ms": statistics.fmean(r["cpu_ms"] for r in rows),
            "median_p50_us": quantile(p50s, 0.50),
            "median_p95_us": quantile(p95s, 0.50),
            "p99_us_of_games": quantile(p99s, 0.95),
            "max_p99_us": p99s[-1],
        }

    pairs = [
        ("bag_nnue_pair", "bag_flux"),
        ("bag_nnue_pair", "bag_nnue_single"),
        ("bag_nnue_single", "bag_flux"),
        ("pimc_nnue_pair", "pimc_flux"),
        ("pimc_flux", "bag_flux"),
        ("pimc_nnue_pair", "bag_nnue_pair"),
    ]
    comparisons = {}
    for idx, (a, b) in enumerate(pairs):
        seeds = sorted(set(by_mode[a]) & set(by_mode[b]))
        diffs = [by_mode[a][s]["pieces"] - by_mode[b][s]["pieces"] for s in seeds]
        lo, hi = paired_bootstrap_ci(diffs, seed=20261221 + idx)
        w, t, l = paired_sign_stats(diffs)
        comparisons[f"{a}_minus_{b}"] = {
            "n": len(diffs),
            "mean_diff": statistics.fmean(diffs),
            "sd_diff": statistics.stdev(diffs),
            "ci95_lo": lo,
            "ci95_hi": hi,
            "wins_a_fewer": w,
            "ties": t,
            "losses_a_more": l,
            "non_o_z_diff": statistics.fmean(
                by_mode[a][s]["non_o_z"] - by_mode[b][s]["non_o_z"] for s in seeds
            ),
        }

    out = {"modes": mode_stats, "paired_comparisons": comparisons}
    with open(OUT_PATH, "w") as f:
        json.dump(out, f, indent=2)

    print("=== Mode Summary (128 seeds, lower pieces = better) ===")
    for m in MODES:
        st = mode_stats[m]
        print(
            f"{m:16s} n={st['n']} fin={st['finished']} top={st['top_out']} "
            f"mean={st['mean']:.3f} sd={st['sd']:.3f} p5={st['p5']:.1f} cvar5={st['cvar5_left']:.2f} "
            f"<=175:{st['hit_175']} <=178:{st['hit_178']} <=180:{st['hit_180']} "
            f"cpu_ms={st['mean_cpu_ms']:.0f} p50/p95/p99={st['median_p50_us']:.0f}/{st['median_p95_us']:.0f}/{st['max_p99_us']}us"
        )
    print("\n=== Paired Bootstrap 95% CI (A - B, negative = A better) ===")
    for k, c in comparisons.items():
        print(
            f"{k:34s} diff={c['mean_diff']:+.3f} [{c['ci95_lo']:+.3f}, {c['ci95_hi']:+.3f}] "
            f"W/T/L={c['wins_a_fewer']}/{c['ties']}/{c['losses_a_more']} nonO_Z={c['non_o_z_diff']:+.3f}"
        )


if __name__ == "__main__":
    main()
