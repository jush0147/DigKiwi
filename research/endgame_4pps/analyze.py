#!/usr/bin/env python3
"""Bootstrap statistical analyzer for 64-game exact-equivalence paired endgame 4-PPS benchmark."""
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
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("research/endgame_4pps/results/blind_64.jsonl")
    recs = [json.loads(l) for l in path.open() if l.strip()]
    n = len(recs)
    mid_locks = sum(r["pre_locks"] for r in recs)
    mid_us = sum(r["mid_sum_us"] for r in recs)
    mid_gt = sum(r["mid_gt250"] for r in recs)

    print(f"=== Endgame 4-PPS Budget Blind Benchmark (N={n} paired 100L games) ===")
    print(
        f"  Mid-game (rem>12): locks={mid_locks} mean_ms={mid_us/mid_locks/1000:.2f}ms "
        f">250ms={mid_gt}/{mid_locks} ({100*mid_gt/mid_locks:.3f}%)"
    )

    base_eg = [r["arms"]["base"]["eg_pieces"] for r in recs]
    base_full_gt = mid_gt + sum(r["arms"]["base"]["eg_gt250"] for r in recs)
    base_full_us = mid_us + sum(r["arms"]["base"]["eg_sum_us"] for r in recs)
    base_full_locks = mid_locks + sum(base_eg)
    base_full_ms = base_full_us / base_full_locks / 1000.0
    base_eg_ms = sum(r["arms"]["base"]["eg_sum_us"] for r in recs) / sum(base_eg) / 1000.0

    for arm in ["base", "eg_w48_h12", "eg_adapt_32"]:
        eg = [r["arms"][arm]["eg_pieces"] for r in recs]
        tot = [r["arms"][arm]["total_pieces"] for r in recs]
        fin = sum(1 for r in recs if r["arms"][arm]["status"] == "finish")
        eg_locks = sum(eg)
        eg_us = sum(r["arms"][arm]["eg_sum_us"] for r in recs)
        eg_gt = sum(r["arms"][arm]["eg_gt250"] for r in recs)
        eg_max_ms = max(r["arms"][arm]["eg_max_us"] for r in recs) / 1000.0
        eg_ms = eg_us / eg_locks / 1000.0

        full_locks = mid_locks + eg_locks
        full_us = mid_us + eg_us
        full_gt = mid_gt + eg_gt
        full_ms = full_us / full_locks / 1000.0

        if arm == "base":
            print(
                f"  {arm:12s}: fin={fin}/{n} tot={mean(tot):.2f} (±{stdev(tot):.2f}) eg={mean(eg):.2f} | "
                f"eg_ms={eg_ms:.1f}ms eg_>250={100*eg_gt/eg_locks:.2f}% ({eg_gt}/{eg_locks}) eg_max={eg_max_ms:.0f}ms | "
                f"FULL_ms={full_ms:.2f}ms FULL_>250={100*full_gt/full_locks:.2f}% ({full_gt}/{full_locks})"
            )
        else:
            diffs = [a - b for a, b in zip(eg, base_eg)]
            md = mean(diffs)
            se = stdev(diffs) / math.sqrt(n)
            lo, hi = boot_ci(diffs)
            w = sum(1 for d in diffs if d < 0)
            t = sum(1 for d in diffs if d == 0)
            l = sum(1 for d in diffs if d > 0)
            eg_speed = 100.0 * (eg_ms - base_eg_ms) / base_eg_ms
            full_speed = 100.0 * (full_ms - base_full_ms) / base_full_ms
            gt_red = 100.0 * (full_gt - base_full_gt) / max(1, base_full_gt)
            print(
                f"  {arm:12s}: fin={fin}/{n} tot={mean(tot):.2f} diff={md:+.3f} ± {se:.3f} CI=[{lo:+.3f}, {hi:+.3f}] "
                f"W/T/L={w}/{t}/{l} sum={sum(diffs):+d} | "
                f"eg_ms={eg_ms:.1f}ms ({eg_speed:+.1f}%) eg_>250={100*eg_gt/eg_locks:.2f}% ({eg_gt}) eg_max={eg_max_ms:.0f}ms | "
                f"FULL_ms={full_ms:.2f}ms ({full_speed:+.1f}%) FULL_>250={100*full_gt/full_locks:.2f}% ({full_gt}, {gt_red:+.1f}%)"
            )


if __name__ == "__main__":
    main()
