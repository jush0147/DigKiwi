#!/usr/bin/env python3
"""Pure-stdlib paired statistical analysis for endgame_nc_bench (both 3-way diag and 2-way --v2eg)."""
import csv
import math
import random
import sys


def paired_stats(diffs, n_boot=20000, n_perm=20000, seed=42):
    rng = random.Random(seed)
    n = len(diffs)
    obs = sum(diffs) / n
    se = math.sqrt(sum((d - obs) ** 2 for d in diffs) / (n * (n - 1))) if n > 1 else 0.0
    boots = sorted(sum(diffs[rng.randrange(n)] for _ in range(n)) / n for _ in range(n_boot))
    lo, hi = boots[int(0.025 * n_boot)], boots[int(0.975 * n_boot)]
    ge = sum(1 for _ in range(n_perm) if abs(sum(d if rng.random() < 0.5 else -d for d in diffs) / n) >= abs(obs) - 1e-12)
    p = (ge + 1) / (n_perm + 1)
    w = sum(d < 0 for d in diffs)
    t = sum(d == 0 for d in diffs)
    l = sum(d > 0 for d in diffs)
    return obs, se, lo, hi, p, w, t, l


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "research/endgame_nc/blind_v2eg_96.csv"
    rows = list(csv.DictReader(open(path)))
    n = len(rows)
    base_eg = [int(r["base_eg"]) for r in rows]
    modes = [("eg_base  ", "base")]
    if "v2eg_eg" in rows[0]:
        modes.append(("eg_sel_v2", "v2eg"))
    if "pure_eg" in rows[0]:
        modes.append(("eg_pure  ", "pure"))
    if "prior_eg" in rows[0]:
        modes.append(("eg_prior ", "prior"))

    print(f"=== Paired Real-100L Endgame (rem <= 14, N = {n} endgames, {path}) ===")
    for tag, pfx in modes:
        arr = [int(r[f"{pfx}_eg"]) for r in rows]
        tot = sum(arr)
        top = sum(int(r[f"{pfx}_top"]) for r in rows)
        ms = sum(float(r[f"{pfx}_ms"]) * int(r[f"{pfx}_eg"]) for r in rows) / max(1, tot)
        mx = max(float(r[f"{pfx}_max"]) for r in rows)
        o250 = sum(int(r[f"{pfx}_o250"]) for r in rows)
        extra = ""
        if f"{pfx}_trig" in rows[0]:
            tr = sum(int(r[f"{pfx}_trig"]) for r in rows)
            sw = sum(int(r[f"{pfx}_sw"]) for r in rows)
            extra = f" | trig={tr}/{tot} ({100*tr/tot:.1f}%), sw={sw}/{tot} ({100*sw/tot:.1f}%)"
        print(f"  {tag}: mean_eg={sum(arr)/n:.3f}, top={top}/{n}, ms={ms:.2f}ms, max={mx:.1f}ms, >250ms={o250}/{tot} ({100*o250/tot:.2f}%){extra}")

    for tag, pfx in modes[1:]:
        arr = [int(r[f"{pfx}_eg"]) for r in rows]
        diffs = [a - b for a, b in zip(arr, base_eg)]
        obs, se, lo, hi, p, w, t, l = paired_stats(diffs)
        print(f"  {tag.strip()} - eg_base: {obs:+.3f} ± {se:.3f} pcs, 95% CI [{lo:+.3f}, {hi:+.3f}], perm p = {p:.4f} ({w}W/{t}T/{l}L)")


if __name__ == "__main__":
    main()
