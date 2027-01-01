#!/usr/bin/env python3
"""Analyze 3-way paired 100L benchmark (allin_80 vs allin_36 vs even_steady_80)."""
import csv
import random
import sys
from collections import defaultdict

def load(paths):
    by_seed = defaultdict(dict)
    for p in paths:
        for row in csv.reader(open(p)):
            if not row:
                continue
            arm, seed, pcs, secs, worst, over, plays, h = (
                row[0], int(row[1]), int(row[2]), float(row[3]),
                float(row[4]), int(row[5]), int(row[6]), row[7]
            )
            by_seed[seed][arm] = {
                "pieces": pcs, "secs": secs, "worst": worst,
                "over": over, "plays": plays, "hash": h,
            }
    return by_seed

def boot(vals, n_boot=10000, seed=42):
    rng = random.Random(seed)
    n = len(vals)
    m = sum(vals) / n
    bs = sorted(sum(vals[rng.randrange(n)] for _ in range(n)) / n for _ in range(n_boot))
    return m, bs[int(0.025 * n_boot)], bs[int(0.975 * n_boot)]

def main():
    by_seed = load(sys.argv[1:])
    arms = ["allin_80", "allin_36", "even_steady_80"]
    seeds = sorted(s for s, d in by_seed.items() if all(a in d for a in arms))
    print(f"Complete 3-way seeds: N = {len(seeds)}")
    for a in arms:
        ps = [by_seed[s][a]["pieces"] for s in seeds]
        plays = sum(by_seed[s][a]["plays"] for s in seeds)
        locks = sum(ps)
        secs = sum(by_seed[s][a]["secs"] for s in seeds)
        le175 = sum(1 for x in ps if x <= 175)
        le180 = sum(1 for x in ps if x <= 180)
        top = sum(1 for x in ps if x >= 999)
        print(f"  {a:16s}: mean={locks/len(ps):.3f} top={top} <=175:{le175} <=180:{le180} plays/lock={plays/locks:.2f} avg_ms={1000*secs/locks:.1f}")
    print("\nPaired comparisons (negative = first arm uses FEWER pieces = BETTER):")
    for a, b in [("even_steady_80", "allin_80"), ("allin_36", "allin_80"), ("even_steady_80", "allin_36")]:
        v = [by_seed[s][a]["pieces"] - by_seed[s][b]["pieces"] for s in seeds]
        m, lo, hi = boot(v)
        w, t, l = sum(x < 0 for x in v), sum(x == 0 for x in v), sum(x > 0 for x in v)
        dp = [by_seed[s][a]["plays"]/by_seed[s][a]["pieces"] - by_seed[s][b]["plays"]/by_seed[s][b]["pieces"] for s in seeds]
        print(f"  {a} - {b}: {m:+.3f} [{lo:+.3f}, {hi:+.3f}] | W/T/L={w}/{t}/{l} | d(plays/lock)={sum(dp)/len(dp):+.2f}")

if __name__ == "__main__":
    main()
