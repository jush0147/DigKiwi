#!/usr/bin/env python3
"""Paired bootstrap analysis for N=32 4-thread V2 Wide 48 + narrow acceleration blind study."""
import csv
import json
import math
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CSV_PATH = ROOT / "blind_32.csv"
SEEDS_PATH = ROOT / "blind_seeds_32.txt"
OUT_JSON = ROOT / "blind_32_summary.json"


def bootstrap_ci(vals, n_boot=10000, seed=20261223):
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
    assert len(seeds) == 32
    by_arm = {"narrow_f32": {}, "narrow_bag_grp": {}, "narrow_p1000": {}}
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

    for arm in by_arm:
        assert len(by_arm[arm]) == 32
        assert set(by_arm[arm].keys()) == set(seeds)

    def arm_stats(arm):
        rows = [by_arm[arm][s] for s in seeds]
        pcs = sorted(r["pieces"] for r in rows)
        n = len(pcs)
        mean_pcs = sum(pcs) / n
        sd_pcs = math.sqrt(sum((x - mean_pcs) ** 2 for x in pcs) / (n - 1))
        tot_ms = sum(r["total_ms"] for r in rows)
        tot_lk = sum(r["pieces"] for r in rows)
        return {
            "n": n,
            "finishes": sum(1 for r in rows if r["status"] == "finish"),
            "mean_pieces": round(mean_pcs, 4),
            "sd_pieces": round(sd_pcs, 4),
            "min_pieces": pcs[0],
            "median_pieces": pcs[n // 2],
            "max_pieces": pcs[-1],
            "mean_game_ms": round(tot_ms / n, 2),
            "mean_lock_ms": round(tot_ms / tot_lk, 3),
            "mean_p99_ms": round(sum(r["p99_ms"] for r in rows) / n, 3),
            "max_lock_ms": round(max(r["max_ms"] for r in rows), 3),
            "total_locks": tot_lk,
            "over_250_locks": sum(r["over_250"] for r in rows),
            "over_250_pct": round(100.0 * sum(r["over_250"] for r in rows) / tot_lk, 3),
        }

    def pair_cmp(a, b):
        ra = [by_arm[a][s] for s in seeds]
        rb = [by_arm[b][s] for s in seeds]
        d_pcs = [x["pieces"] - y["pieces"] for x, y in zip(ra, rb)]
        d_ms = [x["total_ms"] - y["total_ms"] for x, y in zip(ra, rb)]
        pct_ms = [100.0 * (x["total_ms"] - y["total_ms"]) / y["total_ms"] for x, y in zip(ra, rb)]
        pct_lk = [100.0 * (x["mean_lock_ms"] - y["mean_lock_ms"]) / y["mean_lock_ms"] for x, y in zip(ra, rb)]
        exact = sum(1 for d in d_pcs if d == 0)
        faster = sum(1 for d in d_ms if d < 0)
        lo_p, hi_p = bootstrap_ci(d_pcs)
        lo_pct, hi_pct = bootstrap_ci(pct_ms)
        lo_lk, hi_lk = bootstrap_ci(pct_lk)
        lo_ms, hi_ms = bootstrap_ci(d_ms)
        return {
            "exact_piece_match": f"{exact}/{len(seeds)}",
            "faster_games": f"{faster}/{len(seeds)}",
            "delta_pieces_mean": round(sum(d_pcs) / len(d_pcs), 4),
            "delta_pieces_ci95": [round(lo_p, 4), round(hi_p, 4)],
            "wtl": [
                sum(1 for d in d_pcs if d < 0),
                exact,
                sum(1 for d in d_pcs if d > 0),
            ],
            "delta_game_ms_mean": round(sum(d_ms) / len(d_ms), 2),
            "delta_game_ms_ci95": [round(lo_ms, 2), round(hi_ms, 2)],
            "delta_game_pct_mean": round(sum(pct_ms) / len(pct_ms), 3),
            "delta_game_pct_ci95": [round(lo_pct, 3), round(hi_pct, 3)],
            "delta_lock_pct_mean": round(sum(pct_lk) / len(pct_lk), 3),
            "delta_lock_pct_ci95": [round(lo_lk, 3), round(hi_lk, 3)],
        }

    summary = {
        "n_seeds": 32,
        "engine_threads": 4,
        "arms": {k: arm_stats(k) for k in ("narrow_f32", "narrow_bag_grp", "narrow_p1000")},
        "comparisons": {
            "narrow_bag_grp_vs_narrow_f32": pair_cmp("narrow_bag_grp", "narrow_f32"),
            "narrow_p1000_vs_narrow_f32": pair_cmp("narrow_p1000", "narrow_f32"),
            "narrow_p1000_vs_narrow_bag_grp": pair_cmp("narrow_p1000", "narrow_bag_grp"),
        },
    }
    OUT_JSON.write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
