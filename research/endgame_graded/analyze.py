#!/usr/bin/env python3
"""Reproducible analysis of research/endgame_graded/blind_96_all.csv (pure stdlib)."""

import csv
import math
import pathlib
import random

CSV_PATH = pathlib.Path(__file__).with_name("blind_96_all.csv")
VARIANTS = ["eg_base", "eg_graded", "eg_gr_h14", "eg_gr_h14_w72"]


def load_rows():
    lines = [l for l in CSV_PATH.read_text().splitlines() if l and not l.startswith("#")]
    return list(csv.DictReader(lines))


def paired_stats(diffs, n_boot=10000, n_perm=10000, seed=42):
    n = len(diffs)
    m = sum(diffs) / n
    sd = math.sqrt(sum((d - m) ** 2 for d in diffs) / (n - 1))
    se = sd / math.sqrt(n)
    sdiff = sorted(diffs)
    med = sdiff[n // 2] if n % 2 == 1 else 0.5 * (sdiff[n // 2 - 1] + sdiff[n // 2])
    rng = random.Random(seed)
    boots = sorted(sum(diffs[rng.randrange(n)] for _ in range(n)) / n for _ in range(n_boot))
    lo, hi = boots[int(0.025 * n_boot)], boots[int(0.975 * n_boot)]
    obs = abs(m)
    if obs < 1e-12:
        p = 1.0
    else:
        ge = 0
        for _ in range(n_perm):
            s = sum(d if rng.getrandbits(1) else -d for d in diffs) / n
            if abs(s) >= obs - 1e-12:
                ge += 1
        p = (ge + 1) / (n_perm + 1)
    w = sum(d < 0 for d in diffs)
    t = sum(d == 0 for d in diffs)
    l = sum(d > 0 for d in diffs)
    return m, se, lo, hi, p, med, w, t, l


def main():
    rows = load_rows()
    n = len(rows)
    base_ms = sum(float(r["eg_base_ms"]) for r in rows) / n
    print(f"=== Frozen 4-way Real-100L Endgame Benchmark (rem <= 12, N={n}) ===\n")
    print(
        f"{'Variant':15s} | {'Comp':>5s} | {'EgP':>7s} | {'Eg ms':>7s} | {'Max ms':>7s} | {'>250':>4s} | "
        f"{'Diff vs base':>16s} | {'95% CI':>15s} | {'Perm p':>6s} | {'W/T/L':>9s}"
    )
    print("-" * 112)
    for v in VARIANTS:
        comp = sum(int(r[f"{v}_top"]) == 0 for r in rows)
        egp = sum(int(r[f"{v}_eg"]) for r in rows) / n
        ems = sum(float(r[f"{v}_ms"]) for r in rows) / n
        max_ms = max(float(r[f"{v}_max"]) for r in rows)
        o250 = sum(int(r[f"{v}_o250"]) for r in rows)
        pct = 100.0 * (ems / base_ms - 1.0)
        if v == "eg_base":
            print(
                f"{v:15s} | {comp:2d}/{n:2d} | {egp:7.3f} | {ems:6.2f}  | {max_ms:6.1f}  | {o250:4d} | "
                f"{'(control)':>16s} | {'—':>15s} | {'—':>6s} | {'—':>9s}"
            )
        else:
            diffs = [int(r[f"{v}_eg"]) - int(r["eg_base_eg"]) for r in rows]
            m, se, lo, hi, p, med, w, t, l = paired_stats(diffs)
            print(
                f"{v:15s} | {comp:2d}/{n:2d} | {egp:7.3f} | {ems:6.2f}  | {max_ms:6.1f}  | {o250:4d} | "
                f"{m:+.3f} +/- {se:.3f} | [{lo:+.2f}, {hi:+.2f}] | {p:6.4f} | {w:2d}/{t:2d}/{l:2d}  ({pct:+.1f}% ms)"
            )


if __name__ == "__main__":
    main()
