#!/usr/bin/env python3
"""Analyze 3-way paired 100L benchmark (plain vs trial vs cheap) with 0.7x luck control."""
import csv
import random
import sys
from collections import defaultdict

def load_csv(paths):
    by_seed = defaultdict(dict)
    for p in paths:
        with open(p) as f:
            for row in csv.reader(f):
                if not row:
                    continue
                spec = row[0]
                seed = int(row[1])
                pieces = int(row[2])
                secs = float(row[3])
                worst_ms = float(row[4])
                over_250 = int(row[5])
                at = [int(x) for x in row[6:11]]
                plays, other, choices = int(row[11]), int(row[12]), int(row[13])
                h = row[14]
                luck = [float(x) for x in row[15:18]]
                missed = int(row[18])
                by_seed[seed][spec] = {
                    "pieces": pieces, "secs": secs, "worst_ms": worst_ms,
                    "over_250": over_250, "at": at, "plays": plays,
                    "other": other, "choices": choices, "hash": h,
                    "luck": sum(luck), "luck_parts": luck, "missed": missed,
                }
    return by_seed

def boot_ci(vals, n_boot=10000, seed=42):
    rng = random.Random(seed)
    n = len(vals)
    mean = sum(vals) / n
    bs = []
    for _ in range(n_boot):
        s = sum(vals[rng.randrange(n)] for _ in range(n)) / n
        bs.append(s)
    bs.sort()
    lo = bs[int(0.025 * n_boot)]
    hi = bs[int(0.975 * n_boot)]
    return mean, lo, hi

def summarize_pair(by_seed, seeds, a, b, label):
    raw = [by_seed[s][a]["pieces"] - by_seed[s][b]["pieces"] for s in seeds]
    adj = [
        (by_seed[s][a]["pieces"] - by_seed[s][b]["pieces"])
        + 0.7 * (by_seed[s][a]["luck"] - by_seed[s][b]["luck"])
        for s in seeds
    ]
    m_raw, lo_raw, hi_raw = boot_ci(raw)
    m_adj, lo_adj, hi_adj = boot_ci(adj)
    wins = sum(1 for x in raw if x < 0)
    ties = sum(1 for x in raw if x == 0)
    losses = sum(1 for x in raw if x > 0)
    print(f"  {label:18s} | adj(0.7L): {m_adj:+.3f} [{lo_adj:+.3f}, {hi_adj:+.3f}] | raw: {m_raw:+.3f} [{lo_raw:+.3f}, {hi_raw:+.3f}] | W/T/L={wins}/{ties}/{losses}")

def main():
    by_seed = load_csv(sys.argv[1:])
    arms = ["plain", "trial", "48:4:80:0.000001:0:18:100:1"]
    seeds = sorted(s for s, d in by_seed.items() if all(a in d for a in arms))
    print(f"Complete 3-way seeds: N = {len(seeds)}")
    for a in arms:
        ps = [by_seed[s][a]["pieces"] for s in seeds]
        topouts = sum(1 for x in ps if x >= 999)
        mean_p = sum(ps) / len(ps)
        le170 = sum(1 for x in ps if x <= 170)
        le175 = sum(1 for x in ps if x <= 175)
        le180 = sum(1 for x in ps if x <= 180)
        tot_locks = sum(ps)
        tot_secs = sum(by_seed[s][a]["secs"] for s in seeds)
        print(f"  {a:28s}: mean={mean_p:.3f} topouts={topouts} <=170:{le170} <=175:{le175} <=180:{le180} (avg {1000*tot_secs/tot_locks:.1f} ms/lock)")
    print("\nPaired comparisons (negative = first arm uses FEWER pieces = BETTER):")
    summarize_pair(by_seed, seeds, "48:4:80:0.000001:0:18:100:1", "plain", "cheap - plain")
    summarize_pair(by_seed, seeds, "trial", "plain", "trial - plain")
    summarize_pair(by_seed, seeds, "48:4:80:0.000001:0:18:100:1", "trial", "cheap - trial")

if __name__ == "__main__":
    main()
