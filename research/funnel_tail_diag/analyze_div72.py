#!/usr/bin/env python3
"""Pure-stdlib forensic analysis of all 72 non-tied <=172 god-run divergences (sel_v2 vs sel_wide)."""
import csv
import gzip
import sys


def main():
    three_path = sys.argv[1] if len(sys.argv) > 1 else "/tmp/sel_6048/three.csv.gz"
    div_path = sys.argv[2] if len(sys.argv) > 2 else "research/funnel_tail_diag/div_72_all.csv"

    f = gzip.open(three_path, "rt") if three_path.endswith(".gz") else open(three_path)
    three = {r["seed"]: (int(r["net"]), int(r["sel_v2"]), int(r["sel_wide"])) for r in csv.DictReader(f)}
    rows = list(csv.DictReader(open(div_path)))

    data = []
    for r in rows:
        net, v2, wide = three[r["seed"]]
        data.append({
            "seed": r["seed"], "net": net, "v2": v2, "wide": wide, "diff": v2 - wide,
            "lock": int(r["div_lock"]), "rem": int(r["div_rem"]), "cap": int(r["div_cap"]),
            "base_diff": int(r["base_differ"]), "lin_eq_w": int(r["lin_eq_wide"]), "wf24_eq_w": int(r["wf24_eq_wide"]),
        })

    print(f"Total non-tied <=172 god runs: {len(data)} (wide_wins={sum(d['diff']>0 for d in data)}, v2_wins={sum(d['diff']<0 for d in data)})")

    print("\n1. By first-divergence stage (rem):")
    for label, lo, hi in [("Opening 85-100", 85, 100), ("Early-Mid 60-84", 60, 84), ("Mid 35-59", 35, 59), ("Late-Mid 15-34", 15, 34), ("Endgame 1-14", 1, 14)]:
        sub = [d for d in data if lo <= d["rem"] <= hi]
        ww = sum(d["diff"] > 0 for d in sub)
        vw = sum(d["diff"] < 0 for d in sub)
        md = sum(d["diff"] for d in sub) / len(sub) if sub else 0.0
        print(f"  {label:18}: n={len(sub):2d} | wide={ww:2d} vs v2={vw:2d} | mean(v2-wide)={md:+5.2f}")

    print("\n2. By mechanism (base beam vs verifier):")
    for bd, label in [(1, "Base beam disagreed"), (0, "Base beam agreed; verifier differed")]:
        sub = [d for d in data if d["base_diff"] == bd]
        ww = sum(d["diff"] > 0 for d in sub)
        vw = sum(d["diff"] < 0 for d in sub)
        md = sum(d["diff"] for d in sub) / len(sub) if sub else 0.0
        print(f"  {label:38}: n={len(sub):2d} | wide={ww:2d} vs v2={vw:2d} | mean={md:+5.2f}")

    print("\n3. By root cause at first divergence:")
    for label, pred in [
        ("Beam narrowing 256->48 (wf24==wide)", lambda d: d["wf24_eq_w"] == 1),
        ("FINAL 64->24 only (wf24!=wide)", lambda d: d["wf24_eq_w"] == 0),
        ("Fixed by #246 linear (lin==wide)", lambda d: d["lin_eq_w"] == 1),
        ("Persists under linear (lin!=wide)", lambda d: d["lin_eq_w"] == 0),
    ]:
        sub = [d for d in data if pred(d)]
        ww = sum(d["diff"] > 0 for d in sub)
        vw = sum(d["diff"] < 0 for d in sub)
        md = sum(d["diff"] for d in sub) / len(sub) if sub else 0.0
        print(f"  {label:38}: n={len(sub):2d} ({100*len(sub)/len(data):4.1f}%) | wide={ww:2d} vs v2={vw:2d} | mean={md:+5.2f}")


if __name__ == "__main__":
    main()
