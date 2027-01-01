#!/usr/bin/env python3
"""Analyze N=256 coupled skip20_c36 vs skip0_c36 blind results."""
import csv
import random
import sys

def boot(vals, n_boot=20000, seed=42):
    rng = random.Random(seed)
    n = len(vals)
    m = sum(vals) / n
    bs = sorted(sum(vals[rng.randrange(n)] for _ in range(n)) / n for _ in range(n_boot))
    return m, bs[int(0.025 * n_boot)], bs[int(0.975 * n_boot)]

def main():
    rows = []
    for p in sys.argv[1:]:
        for r in csv.reader(open(p)):
            if not r:
                continue
            rows.append({
                "seed": int(r[0]), "tag": r[1], "div": int(r[2]),
                "l0": int(r[3]), "l20": int(r[4]), "diff": int(r[5]), "top": int(r[6]),
            })
    n = len(rows)
    same = sum(1 for r in rows if r["tag"] == "same")
    div = [r for r in rows if r["tag"] == "div"]
    top = sum(r["top"] for r in rows)
    diffs = [r["diff"] for r in rows]
    m, lo, hi = boot(diffs)
    w = sum(1 for d in diffs if d < 0)
    t = sum(1 for d in diffs if d == 0)
    l = sum(1 for d in diffs if d > 0)
    m_div, lo_div, hi_div = boot([r["diff"] for r in div])
    le175_0 = sum(1 for r in div if r["l0"] <= 175)
    le175_20 = sum(1 for r in div if r["l20"] <= 175)
    le180_0 = sum(1 for r in div if r["l0"] <= 180)
    le180_20 = sum(1 for r in div if r["l20"] <= 180)
    print(f"N = {n} fresh blind seeds | topouts = {top} | same_game = {same}/{n} ({100*same/n:.1f}%) | diverged = {len(div)}/{n} ({100*len(div)/n:.1f}%)")
    print(f"  ALL N={n}: skip20_c36 - skip0_c36 = {m:+.3f} [{lo:+.3f}, {hi:+.3f}] pcs | W/T/L = {w}/{t}/{l}")
    print(f"  DIVERGED (n={len(div)}): diff = {m_div:+.3f} [{lo_div:+.3f}, {hi_div:+.3f}] pcs | <=175: {le175_0}->{le175_20} | <=180: {le180_0}->{le180_20}")
    # Also check diverged_at < 12 vs 12..19
    d0_11 = [r["diff"] for r in div if r["div"] < 12]
    d12_19 = [r["diff"] for r in div if r["div"] >= 12]
    if d0_11:
        print(f"  First switch in 0..11 (n={len(d0_11)}): mean diff = {sum(d0_11)/len(d0_11):+.3f} pcs")
    if d12_19:
        print(f"  First switch in 12..19 (n={len(d12_19)}): mean diff = {sum(d12_19)/len(d12_19):+.3f} pcs")

if __name__ == "__main__":
    main()
