#!/usr/bin/env python3
"""Reproducible analysis of research/funnel_slow/blind_100l_n16_all.csv (pure Python stdlib)."""

import csv
import math
import pathlib
import random

CSV_PATH = pathlib.Path(__file__).with_name("blind_100l_n16_all.csv")


def load_rows():
    lines = [l for l in CSV_PATH.read_text().splitlines() if l and not l.startswith("#")]
    return list(csv.DictReader(lines))


def summarize(subset, label):
    n = len(subset)
    base = [int(r["base_p"]) for r in subset]
    slow = [int(r["slow_p"]) for r in subset]
    diff = [int(r["diff"]) for r in subset]
    m = sum(diff) / n
    sd = math.sqrt(sum((d - m) ** 2 for d in diff) / (n - 1))
    se = sd / math.sqrt(n)
    rng = random.Random(42)
    boots = sorted(sum(diff[rng.randrange(n)] for _ in range(n)) / n for _ in range(10000))
    lo, hi = boots[250], boots[9750]
    sdiff = sorted(diff)
    med = sdiff[n // 2] if n % 2 == 1 else 0.5 * (sdiff[n // 2 - 1] + sdiff[n // 2])
    w = sum(d < 0 for d in diff)
    t = sum(d == 0 for d in diff)
    l = sum(d > 0 for d in diff)
    print(
        f"{label:24s} | N={n:2d} | base={sum(base)/n:.2f} | slow={sum(slow)/n:.2f} | "
        f"diff={m:+.3f} +/- {se:.3f} | 95%CI [{lo:+.2f}, {hi:+.2f}] | med={med:+.1f} | W/T/L={w}/{t}/{l}"
    )


def main():
    rows = load_rows()
    summarize(rows, "All 16 games")
    summarize([r for r in rows if int(r["base_p"]) < 210], "Excl base=221 outlier")

    flips = sum(int(r["flips"]) for r in rows)
    mids = sum(int(r["mid_locks"]) for r in rows)
    topouts = sum(int(r["topouts"]) for r in rows)
    print(
        f"Timing (all 16): base_ms={sum(float(r['base_ms']) for r in rows)/len(rows):.1f}, "
        f"slow_ms={sum(float(r['slow_ms']) for r in rows)/len(rows):.1f}, "
        f"mean_p95={sum(float(r['slow_p95_ms']) for r in rows)/len(rows):.1f}, "
        f"flip_rate={100*flips/mids:.2f}%, topouts={topouts}"
    )
    # Games 3-4 had brief CPU contention from a timed-out previous process (piece counts unaffected)
    clean = [r for r in rows if int(r["game"]) not in (3, 4)]
    print(
        f"Timing (14 uncontended): base_ms={sum(float(r['base_ms']) for r in clean)/len(clean):.1f}, "
        f"slow_ms={sum(float(r['slow_ms']) for r in clean)/len(clean):.1f}, "
        f"mean_p95={sum(float(r['slow_p95_ms']) for r in clean)/len(clean):.1f}"
    )


if __name__ == "__main__":
    main()
