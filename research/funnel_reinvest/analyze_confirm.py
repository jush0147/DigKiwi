#!/usr/bin/env python3
"""Reproducible analysis of independent N=64 confirmation & pooled N=112 (pure stdlib)."""

import csv
import math
import pathlib
import random

DIR = pathlib.Path(__file__).parent
CONFIRM_CSV = DIR / "confirm_64_all.csv"
INITIAL_CSV = DIR / "blind_48_all.csv"


def load_csv(path):
    lines = [l for l in path.read_text().splitlines() if l and not l.startswith("#")]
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


def report(rows, label):
    n = len(rows)
    base_comp = [r for r in rows if int(r["base_top"]) == 0]
    w72_comp = [r for r in rows if int(r["fun192_w72_top"]) == 0]
    both = [r for r in rows if int(r["base_top"]) == 0 and int(r["fun192_w72_top"]) == 0]

    bm_mid = sum(float(r["base_mid_ms"]) for r in rows) / n
    wm_mid = sum(float(r["fun192_w72_mid_ms"]) for r in rows) / n
    bm_all = sum(float(r["base_all_ms"]) for r in rows) / n
    wm_all = sum(float(r["fun192_w72_all_ms"]) for r in rows) / n
    w_max = max(float(r["fun192_w72_max_ms"]) for r in rows)
    b_max = max(float(r["base_max_ms"]) for r in rows)
    b_o250 = sum(int(r["base_o250"]) for r in rows)
    w_o250 = sum(int(r["fun192_w72_o250"]) for r in rows)

    diffs = [int(r["fun192_w72_p"]) - int(r["base_p"]) for r in both]
    m, se, lo, hi, p, med, w, t, l = paired_stats(diffs)

    b_sub175 = sum(int(r["base_p"]) <= 175 for r in base_comp)
    w_sub175 = sum(int(r["fun192_w72_p"]) <= 175 for r in w72_comp)
    b_sub170 = sum(int(r["base_p"]) <= 170 for r in base_comp)
    w_sub170 = sum(int(r["fun192_w72_p"]) <= 170 for r in w72_comp)

    print(f"=== {label} (N={n}, completed-both={len(both)}) ===")
    print(
        f"  base      : comp={len(base_comp)}/{n}, meanP={sum(int(r['base_p']) for r in base_comp)/len(base_comp):.3f}, "
        f"mid={bm_mid:.2f}ms, all={bm_all:.2f}ms, max={b_max:.1f}ms, >250ms={b_o250}, <=175:{b_sub175}, <=170:{b_sub170}"
    )
    print(
        f"  fun192_w72: comp={len(w72_comp)}/{n}, meanP={sum(int(r['fun192_w72_p']) for r in w72_comp)/len(w72_comp):.3f}, "
        f"mid={wm_mid:.2f}ms ({100*(wm_mid/bm_mid-1):+.1f}%), all={wm_all:.2f}ms ({100*(wm_all/bm_all-1):+.1f}%), "
        f"max={w_max:.1f}ms, >250ms={w_o250}, <=175:{w_sub175}, <=170:{w_sub170}"
    )
    print(
        f"  Paired diff (comp-both, N={len(both)}): {m:+.3f} +/- {se:.3f} | "
        f"95%CI [{lo:+.2f}, {hi:+.2f}] | perm p={p:.4f} | med={med:+.1f} | W/T/L={w}/{t}/{l}"
    )
    print()


def main():
    c64 = load_csv(CONFIRM_CSV)
    i48 = load_csv(INITIAL_CSV)
    report(c64, "Independent Pre-Registered Confirmation")
    report(i48, "Initial #260 Blind Benchmark")
    report(i48 + c64, "Pooled Total (Initial 48 + Confirmation 64)")


if __name__ == "__main__":
    main()
