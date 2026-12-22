#!/usr/bin/env python3
"""Exact paired bootstrap analysis for N=256 stock wide_v2 vs V2Eval-35 blind test."""
import csv
import json
import math
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CSV_PATH = ROOT / "blind_256.csv"
SEEDS_PATH = ROOT / "blind_seeds_256.txt"
OUT_JSON = ROOT / "blind_256_summary.json"


def bootstrap_ci(vals, n_boot=10000, seed=20261222):
    rng = random.Random(seed)
    n = len(vals)
    means = []
    for _ in range(n_boot):
        s = 0.0
        for _ in range(n):
            s += vals[rng.randrange(n)]
        means.append(s / n)
    means.sort()
    return means[int(0.025 * n_boot)], means[int(0.975 * n_boot)]


def main():
    seeds = [int(l.strip()) for l in SEEDS_PATH.read_text().splitlines() if l.strip()]
    assert len(seeds) == 256, f"expected 256 seeds, got {len(seeds)}"

    by_arm = {"stock": {}, "v2eval_35": {}}
    with CSV_PATH.open() as f:
        for row in csv.DictReader(f):
            s = int(row["seed"])
            by_arm[row["arm"]][s] = {
                "status": row["status"],
                "pieces": int(row["pieces"]),
                "total_ms": float(row["total_ms"]),
                "mean_lock_ms": float(row["mean_lock_ms"]),
                "p99_ms": float(row["p99_ms"]),
                "max_ms": float(row["max_ms"]),
                "over_250": int(row["over_250"]),
            }

    for arm in ("stock", "v2eval_35"):
        assert len(by_arm[arm]) == 256, f"{arm}: {len(by_arm[arm])}"
        assert set(by_arm[arm].keys()) == set(seeds)

    s_pcs = [by_arm["stock"][s]["pieces"] for s in seeds]
    v_pcs = [by_arm["v2eval_35"][s]["pieces"] for s in seeds]
    diffs = [v - s for v, s in zip(v_pcs, s_pcs)]

    def arm_stats(arm):
        rows = [by_arm[arm][s] for s in seeds]
        pcs = sorted(r["pieces"] for r in rows)
        n = len(pcs)
        mean = sum(pcs) / n
        sd = math.sqrt(sum((x - mean) ** 2 for x in pcs) / (n - 1))
        tot_ms = sum(r["total_ms"] for r in rows)
        tot_lk = sum(r["pieces"] for r in rows)
        return {
            "n": n,
            "finishes": sum(1 for r in rows if r["status"] == "finish"),
            "mean_pieces": round(mean, 4),
            "sd_pieces": round(sd, 4),
            "min_pieces": pcs[0],
            "p10_pieces": pcs[int(0.10 * n)],
            "median_pieces": pcs[n // 2],
            "p90_pieces": pcs[int(0.90 * n)],
            "max_pieces": pcs[-1],
            "le_170": sum(1 for x in pcs if x <= 170),
            "le_175": sum(1 for x in pcs if x <= 175),
            "le_180": sum(1 for x in pcs if x <= 180),
            "mean_game_ms": round(tot_ms / n, 2),
            "mean_lock_ms": round(tot_ms / tot_lk, 3),
            "mean_p99_ms": round(sum(r["p99_ms"] for r in rows) / n, 3),
            "max_lock_ms": round(max(r["max_ms"] for r in rows), 3),
            "total_locks": tot_lk,
            "over_250_locks": sum(r["over_250"] for r in rows),
        }

    d_mean = sum(diffs) / len(diffs)
    d_sd = math.sqrt(sum((x - d_mean) ** 2 for x in diffs) / (len(diffs) - 1))
    d_se = d_sd / math.sqrt(len(diffs))
    ci_lo, ci_hi = bootstrap_ci(diffs)
    t_stat = d_mean / d_se
    wins = sum(1 for d in diffs if d < 0)
    ties = sum(1 for d in diffs if d == 0)
    losses = sum(1 for d in diffs if d > 0)

    # Normal approx two-sided p-value (exact enough for df=255)
    p_two = math.erfc(abs(t_stat) / math.sqrt(2.0))
    p_one = 0.5 * math.erfc(-t_stat / math.sqrt(2.0))

    shards = []
    for k in range(4):
        sub_s = s_pcs[k * 64 : (k + 1) * 64]
        sub_v = v_pcs[k * 64 : (k + 1) * 64]
        sub_d = [v - s for v, s in zip(sub_v, sub_s)]
        dm = sum(sub_d) / 64.0
        dse = math.sqrt(sum((x - dm) ** 2 for x in sub_d) / (63 * 64))
        shards.append(
            {
                "shard": k,
                "stock_mean": round(sum(sub_s) / 64.0, 4),
                "v2eval_35_mean": round(sum(sub_v) / 64.0, 4),
                "delta": round(dm, 4),
                "se": round(dse, 4),
                "wtl": [
                    sum(1 for d in sub_d if d < 0),
                    sum(1 for d in sub_d if d == 0),
                    sum(1 for d in sub_d if d > 0),
                ],
            }
        )

    summary = {
        "n_seeds": 256,
        "stock": arm_stats("stock"),
        "v2eval_35": arm_stats("v2eval_35"),
        "paired_delta_v2_minus_stock": {
            "mean": round(d_mean, 4),
            "sd": round(d_sd, 4),
            "se": round(d_se, 4),
            "ci95_bootstrap": [round(ci_lo, 4), round(ci_hi, 4)],
            "ci95_normal": [round(d_mean - 1.96 * d_se, 4), round(d_mean + 1.96 * d_se, 4)],
            "t_stat": round(t_stat, 4),
            "p_one_sided_less": round(p_one, 5),
            "p_two_sided": round(p_two, 5),
            "wins": wins,
            "ties": ties,
            "losses": losses,
            "decision_supported_ci_upper_lt_0": bool(ci_hi < 0.0),
        },
        "shards": shards,
    }
    OUT_JSON.write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
