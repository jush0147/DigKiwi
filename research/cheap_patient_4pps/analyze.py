#!/usr/bin/env python3
"""Analyze N=128 paired steady_36 vs cheap_tilt135_36 (mean, std, quantiles, and entropic tail score)."""
import csv
import math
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

def tail_score(xs, alpha):
    # -1/alpha * ln(mean(exp(-alpha * (x - 180)))) + 180  (lower = better left tail)
    m = min(xs)
    s = sum(math.exp(-alpha * (x - m)) for x in xs) / len(xs)
    return m - math.log(s) / alpha

def boot_fn(pairs, fn, n_boot=20000, seed=42):
    rng = random.Random(seed)
    n = len(pairs)
    est = fn(pairs)
    bs = []
    for _ in range(n_boot):
        samp = [pairs[rng.randrange(n)] for _ in range(n)]
        bs.append(fn(samp))
    bs.sort()
    return est, bs[int(0.025 * n_boot)], bs[int(0.975 * n_boot)]

def main():
    by_seed = load(sys.argv[1:])
    a0, a1 = "steady_36", "cheap_tilt135_36"
    seeds = sorted(s for s, d in by_seed.items() if a0 in d and a1 in d)
    print(f"Complete paired seeds: N = {len(seeds)}")
    for a in (a0, a1):
        ps = sorted(by_seed[s][a]["pieces"] for s in seeds)
        n = len(ps)
        mean = sum(ps) / n
        sd = (sum((x - mean) ** 2 for x in ps) / (n - 1)) ** 0.5
        t72 = tail_score(ps, 0.72)
        t89 = tail_score(ps, 0.89)
        top = sum(1 for x in ps if x >= 999)
        le170 = sum(1 for x in ps if x <= 170)
        le175 = sum(1 for x in ps if x <= 175)
        le180 = sum(1 for x in ps if x <= 180)
        secs = sum(by_seed[s][a]["secs"] for s in seeds)
        locks = sum(ps)
        print(
            f"  {a:18s}: mean={mean:.3f} sd={sd:.2f} min={ps[0]} p10={ps[n//10]} "
            f"<=170:{le170} <=175:{le175} <=180:{le180} | Tail0.72={t72:.3f} Tail0.89={t89:.3f} "
            f"| top={top} avg_ms(1t)={1000*secs/locks:.1f}"
        )
    pairs = [(by_seed[s][a1]["pieces"], by_seed[s][a0]["pieces"]) for s in seeds]
    m_mean, lo_m, hi_m = boot_fn(pairs, lambda ps: sum(x - y for x, y in ps) / len(ps))
    m_t72, lo_72, hi_72 = boot_fn(pairs, lambda ps: tail_score([x for x, _ in ps], 0.72) - tail_score([y for _, y in ps], 0.72))
    m_t89, lo_89, hi_89 = boot_fn(pairs, lambda ps: tail_score([x for x, _ in ps], 0.89) - tail_score([y for _, y in ps], 0.89))
    w = sum(1 for x, y in pairs if x < y)
    t = sum(1 for x, y in pairs if x == y)
    l = sum(1 for x, y in pairs if x > y)
    print("\nPaired (cheap_tilt135_36 - steady_36; negative = cheap_tilt135_36 BETTER):")
    print(f"  Mean pcs : {m_mean:+.3f} [{lo_m:+.3f}, {hi_m:+.3f}] | W/T/L={w}/{t}/{l}")
    print(f"  Tail 0.72: {m_t72:+.3f} [{lo_72:+.3f}, {hi_72:+.3f}] (165-pc saddle-point)")
    print(f"  Tail 0.89: {m_t89:+.3f} [{lo_89:+.3f}, {hi_89:+.3f}] (156-pc saddle-point)")

if __name__ == "__main__":
    main()
