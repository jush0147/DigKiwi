#!/usr/bin/env python3
"""Bootstrap statistical analyzer for 64-game 3-arm exact-equivalence paired endgame blind benchmark."""
import json
import math
import random
import sys
from pathlib import Path


def mean(xs):
    return sum(xs) / len(xs)


def stdev(xs):
    m = mean(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))


def boot_ci(xs, n_boot=10000, seed=20261227):
    rng = random.Random(seed)
    n = len(xs)
    boots = sorted(sum(xs[rng.randrange(n)] for _ in range(n)) / n for _ in range(n_boot))
    return boots[int(0.025 * n_boot)], boots[int(0.975 * n_boot)]


def main():
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("research/endgame_exact/results/blind_64.jsonl")
    recs = [json.loads(l) for l in path.open() if l.strip()]
    n = len(recs)
    print(f"=== Endgame Exact-Depth 3-Arm Blind Benchmark (N={n} paired 100L games) ===")
    base_eg = [r["arms"]["base"]["eg_pieces"] for r in recs]
    base_tot = [r["arms"]["base"]["total_pieces"] for r in recs]

    for arm in ["base", "eg_h14_stock", "eg_h14_exact"]:
        eg = [r["arms"][arm]["eg_pieces"] for r in recs]
        tot = [r["arms"][arm]["total_pieces"] for r in recs]
        fin = sum(1 for r in recs if r["arms"][arm]["status"] == "finish")
        ms = [r["arms"][arm]["eg_mean_ms"] for r in recs]
        gt = sum(r["arms"][arm]["eg_gt250"] for r in recs)
        eg_locks = sum(eg)
        diffs = [a - b for a, b in zip(eg, base_eg)]
        if arm == "base":
            print(
                f"  {arm:13s}: fin={fin}/{n} tot={mean(tot):.2f} (±{stdev(tot):.2f}) "
                f"eg={mean(eg):.2f} (±{stdev(eg):.2f}) eg_ms={mean(ms):.1f}ms eg_>250={100*gt/eg_locks:.2f}% ({gt}/{eg_locks})"
            )
        else:
            md = mean(diffs)
            se = stdev(diffs) / math.sqrt(n)
            lo, hi = boot_ci(diffs)
            w = sum(1 for d in diffs if d < 0)
            t = sum(1 for d in diffs if d == 0)
            l = sum(1 for d in diffs if d > 0)
            print(
                f"  {arm:13s}: fin={fin}/{n} tot={mean(tot):.2f} (±{stdev(tot):.2f}) "
                f"eg={mean(eg):.2f} diff={md:+.3f} ± {se:.3f} CI=[{lo:+.3f}, {hi:+.3f}] "
                f"W/T/L={w}/{t}/{l} sum={sum(diffs):+d} | eg_ms={mean(ms):.1f}ms eg_>250={100*gt/eg_locks:.2f}% ({gt}/{eg_locks})"
            )

    # Direct exact_depth vs h14_stock increment
    inc = [r["arms"]["eg_h14_exact"]["eg_pieces"] - r["arms"]["eg_h14_stock"]["eg_pieces"] for r in recs]
    lo, hi = boot_ci(inc)
    w = sum(1 for d in inc if d < 0)
    t = sum(1 for d in inc if d == 0)
    l = sum(1 for d in inc if d > 0)
    print(
        f"  [Increment] eg_h14_exact - eg_h14_stock: {mean(inc):+.3f} ± {stdev(inc)/math.sqrt(n):.3f} "
        f"CI=[{lo:+.3f}, {hi:+.3f}] W/T/L={w}/{t}/{l} sum={sum(inc):+d}"
    )


if __name__ == "__main__":
    main()
