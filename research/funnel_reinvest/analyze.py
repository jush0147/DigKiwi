#!/usr/bin/env python3
"""Reproducible statistical analysis of research/funnel_reinvest/blind_48_all.csv (pure stdlib)."""

import csv
import math
import pathlib
import random

CSV_PATH = pathlib.Path(__file__).with_name("blind_48_all.csv")
VARIANTS = ["base", "fun192_h10", "fun192_w72", "s1152_f224"]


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
    # Two-sided paired sign-flip permutation p-value
    obs = abs(m)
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
    print(f"=== Frozen 4-way Real-100L Blind Benchmark (N={n}) ===")
    print()
    print(
        f"{'Variant':12s} | {'Comp':>6s} | {'MeanP(comp)':>11s} | {'Mid ms':>7s} | "
        f"{'All ms':>7s} | {'Max ms':>7s} | {'>250ms':>6s}"
    )
    print("-" * 76)
    base_mid = sum(float(r["base_mid_ms"]) for r in rows) / n
    for v in VARIANTS:
        comp_rows = [r for r in rows if int(r[f"{v}_top"]) == 0]
        mean_p = sum(int(r[f"{v}_p"]) for r in comp_rows) / len(comp_rows)
        mid_ms = sum(float(r[f"{v}_mid_ms"]) for r in rows) / n
        all_ms = sum(float(r[f"{v}_all_ms"]) for r in rows) / n
        max_ms = max(float(r[f"{v}_max_ms"]) for r in rows)
        o250 = sum(int(r[f"{v}_o250"]) for r in rows)
        pct = 100.0 * (mid_ms / base_mid - 1.0)
        print(
            f"{v:12s} | {len(comp_rows):2d}/{n:2d}  | {mean_p:11.3f} | {mid_ms:6.2f}  | "
            f"{all_ms:6.2f}  | {max_ms:6.1f}  | {o250:6d}  ({pct:+.1f}% mid)"
        )

    print("\n=== Paired Comparison vs base (Completed-Both Games, Excluding 2 Base Topouts) ===")
    for v in VARIANTS[1:]:
        both = [r for r in rows if int(r["base_top"]) == 0 and int(r[f"{v}_top"]) == 0]
        diffs = [int(r[f"{v}_p"]) - int(r["base_p"]) for r in both]
        m, se, lo, hi, p, med, w, t, l = paired_stats(diffs)
        print(
            f"  {v:12s} vs base (N={len(both):2d}): diff={m:+.3f} +/- {se:.3f} | "
            f"95%CI [{lo:+.2f}, {hi:+.2f}] | perm p={p:.4f} | med={med:+.1f} | W/T/L={w}/{t}/{l}"
        )

    print("\n=== Paired Comparison: All 48 Games (Raw Pieces, Topout Penalty NOT Applied) ===")
    for v in VARIANTS[1:]:
        diffs = [int(r[f"{v}_p"]) - int(r["base_p"]) for r in rows]
        m, se, lo, hi, p, med, w, t, l = paired_stats(diffs)
        print(
            f"  {v:12s} vs base (N={n:2d}): diff={m:+.3f} +/- {se:.3f} | "
            f"95%CI [{lo:+.2f}, {hi:+.2f}] | perm p={p:.4f} | med={med:+.1f} | W/T/L={w}/{t}/{l}"
        )

    print("\n=== Direct Head-to-Head: fun192_w72 vs fun192_h10 (All 48 Games, Both 48/48 Completed) ===")
    diffs = [int(r["fun192_w72_p"]) - int(r["fun192_h10_p"]) for r in rows]
    m, se, lo, hi, p, med, w, t, l = paired_stats(diffs)
    print(
        f"  fun192_w72 vs fun192_h10 (N={n:2d}): diff={m:+.3f} +/- {se:.3f} | "
        f"95%CI [{lo:+.2f}, {hi:+.2f}] | perm p={p:.4f} | med={med:+.1f} | W/T/L={w}/{t}/{l}"
    )

    print("\n=== Direct Head-to-Head: fun192_w72 vs s1152_f224 (47 Completed-Both Games) ===")
    both = [r for r in rows if int(r["s1152_f224_top"]) == 0]
    diffs = [int(r["fun192_w72_p"]) - int(r["s1152_f224_p"]) for r in both]
    m, se, lo, hi, p, med, w, t, l = paired_stats(diffs)
    print(
        f"  fun192_w72 vs s1152_f224 (N={len(both):2d}): diff={m:+.3f} +/- {se:.3f} | "
        f"95%CI [{lo:+.2f}, {hi:+.2f}] | perm p={p:.4f} | med={med:+.1f} | W/T/L={w}/{t}/{l}"
    )


if __name__ == "__main__":
    main()
