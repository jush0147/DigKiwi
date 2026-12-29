#!/usr/bin/env python3
"""Pure-stdlib paired statistical analysis for exact-completion NC endgame benchmark (rem <= 14)."""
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
    path = sys.argv[1] if len(sys.argv) > 1 else "research/endgame_nc/diag_96.csv"
    rows = list(csv.DictReader(open(path)))
    n = len(rows)
    base_eg = [int(r["base_eg"]) for r in rows]
    pure_eg = [int(r["pure_eg"]) for r in rows]
    prior_eg = [int(r["prior_eg"]) for r in rows]

    print(f"=== Paired Real-100L Endgame (rem <= 14, N = {n} endgames) ===")
    for tag, arr, top_k, ms_k, max_k, o250_k, tr_k, sw_k in [
        ("eg_base ", base_eg, "base_top", "base_ms", "base_max", "base_o250", None, None),
        ("eg_pure ", pure_eg, "pure_top", "pure_ms", "pure_max", "pure_o250", "pure_trig", "pure_sw"),
        ("eg_prior", prior_eg, "prior_top", "prior_ms", "prior_max", "prior_o250", "prior_trig", "prior_sw"),
    ]:
        tot_l = sum(arr)
        top = sum(int(r[top_k]) for r in rows)
        ms = sum(float(r[ms_k]) * int(r[top_k.replace("_top", "_eg")]) for r in rows) / max(1, tot_l)
        mx = max(float(r[max_k]) for r in rows)
        o250 = sum(int(r[o250_k]) for r in rows)
        extra = ""
        if tr_k:
            tr = sum(int(r[tr_k]) for r in rows)
            sw = sum(int(r[sw_k]) for r in rows)
            extra = f" | trig={tr}/{tot_l} ({100*tr/tot_l:.1f}%), sw={sw}/{tot_l} ({100*sw/tot_l:.1f}%)"
        print(f"  {tag}: mean_eg={sum(arr)/n:.3f}, top={top}/{n}, ms={ms:.1f}ms, max={mx:.1f}ms, >250ms={o250}/{tot_l} ({100*o250/tot_l:.2f}%){extra}")

    for name, arr in [("eg_pure  - eg_base", pure_eg), ("eg_prior - eg_base", prior_eg)]:
        diffs = [a - b for a, b in zip(arr, base_eg)]
        obs, se, lo, hi, p, w, t, l = paired_stats(diffs)
        print(f"  {name}: {obs:+.3f} ± {se:.3f} pcs, 95% CI [{lo:+.3f}, {hi:+.3f}], perm p = {p:.4f} ({w}W/{t}T/{l}L)")


if __name__ == "__main__":
    main()
