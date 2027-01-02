#!/usr/bin/env python3
"""Analyze 128 fresh blind paired 100L games: steady_36 vs cheap_refit_36."""
import csv
import math
import random
import statistics
import sys


def tail_score(xs, lam):
    m = min(xs)
    avg = sum(math.exp(-lam * (x - m)) for x in xs) / len(xs)
    return m - math.log(avg) / lam


def boot_ci(vals, fn, n_boot=10000, seed=42):
    rng = random.Random(seed)
    n = len(vals)
    est = fn(vals)
    samples = []
    for _ in range(n_boot):
        draw = [vals[rng.randrange(n)] for _ in range(n)]
        samples.append(fn(draw))
    samples.sort()
    return est, samples[int(0.025 * n_boot)], samples[int(0.975 * n_boot)]


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "research/cheap_patient_refit/results/games_128_paired.csv"
    by_seed = {}
    with open(path) as f:
        for row in csv.DictReader(f):
            by_seed.setdefault(row["seed"], {})[row["arm"]] = {
                "locks": int(row["locks"]),
                "secs": float(row["secs"]),
                "worst_ms": float(row["worst_ms"]),
                "over_250ms": int(row["over_250ms"]),
                "plays": int(row["plays"]),
                "hash": row["hash"],
            }
    pairs = [(s, d["steady_36"], d["cheap_refit_36"]) for s, d in by_seed.items() if "steady_36" in d and "cheap_refit_36" in d]
    print(f"Complete pairs: {len(pairs)} (unique seeds: {len(by_seed)})")

    for name, idx in [("steady_36", 1), ("cheap_refit_36", 2)]:
        xs = [p[idx]["locks"] for p in pairs]
        topouts = sum(x >= 999 for x in xs)
        secs = sum(p[idx]["secs"] for p in pairs)
        tot_locks = sum(xs)
        plays = sum(p[idx]["plays"] for p in pairs)
        print(
            f"  {name:16s} | mean={statistics.mean(xs):.3f} sd={statistics.stdev(xs):.2f} "
            f"min={min(xs)} <=170:{sum(x<=170 for x in xs)} <=175:{sum(x<=175 for x in xs)} <=180:{sum(x<=180 for x in xs)} "
            f"Tail0.72={tail_score(xs, 0.72):.3f} Tail0.89={tail_score(xs, 0.89):.3f} "
            f"topouts={topouts} ms/lock(1t)={1000*secs/tot_locks:.1f} plays/lock={plays/tot_locks:.2f}"
        )

    diffs = [p[2]["locks"] - p[1]["locks"] for p in pairs]
    wins = sum(d < 0 for d in diffs)
    ties = sum(d == 0 for d in diffs)
    losses = sum(d > 0 for d in diffs)
    exact_same = sum(p[1]["hash"] == p[2]["hash"] for p in pairs)
    mean_d, mean_lo, mean_hi = boot_ci(diffs, lambda v: sum(v) / len(v))
    t72_d, t72_lo, t72_hi = boot_ci(pairs, lambda ps: tail_score([p[2]["locks"] for p in ps], 0.72) - tail_score([p[1]["locks"] for p in ps], 0.72))
    t89_d, t89_lo, t89_hi = boot_ci(pairs, lambda ps: tail_score([p[2]["locks"] for p in ps], 0.89) - tail_score([p[1]["locks"] for p in ps], 0.89))

    print("\nPaired (cheap_refit_36 - steady_36; negative = cheap_refit_36 better):")
    print(f"  Mean     : {mean_d:+.3f} [{mean_lo:+.3f}, {mean_hi:+.3f}] pcs (W/T/L = {wins}/{ties}/{losses}, exact_same={exact_same})")
    print(f"  Tail0.72 : {t72_d:+.3f} [{t72_lo:+.3f}, {t72_hi:+.3f}] pcs (T=1.35 * 0.535)")
    print(f"  Tail0.89 : {t89_d:+.3f} [{t89_lo:+.3f}, {t89_hi:+.3f}] pcs (T=1.67 * 0.535)")


if __name__ == "__main__":
    main()
