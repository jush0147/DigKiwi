#!/usr/bin/env python3
"""Analyze unbiased split-half CRN opening audit (N=64 fresh OS-random openings)."""
import json
import random
import sys


def boot_ci(vals, n_boot=10000, seed=42):
    n = len(vals)
    mean = sum(vals) / n
    rng = random.Random(seed)
    bs = []
    for _ in range(n_boot):
        bs.append(sum(vals[rng.randrange(n)] for _ in range(n)) / n)
    bs.sort()
    return mean, bs[int(0.025 * n_boot)], bs[int(0.975 * n_boot)]


def mean_cols(m):
    return [sum(r[j] for r in m) / len(m) for j in range(len(m[0]))]


def main():
    recs = []
    for p in sys.argv[1:]:
        for line in open(p):
            if line.strip():
                recs.append(json.loads(line))
    n = len(recs)
    avg_k = sum(r["k"] for r in recs) / n
    tot_ov = sum(r["ov_a"] + r["ov_b"] for r in recs)
    tot_roll = sum((len(r["costs_a"]) + len(r["costs_b"])) * r["k"] for r in recs)
    avg_l = sum(r["locked"] for r in recs) / n

    print(f"Loaded N={n} independent opening boards | mean lock={avg_l:.1f} | avg K={avg_k:.2f} | rollouts={tot_roll:,} | overflows={tot_ov}")

    d_top6, d_top2, d_g100, d_omni, d_naive = [], [], [], [], []
    sw_a = sw_b = both_same = 0
    blunders = []
    for r in recs:
        ca, cb = r["costs_a"], r["costs_b"]
        k = r["k"]
        ma, mb = mean_cols(ca), mean_cols(cb)
        mall = [0.5 * (ma[j] + mb[j]) for j in range(k)]
        ba = min(range(k), key=lambda j: ma[j])
        bb = min(range(k), key=lambda j: mb[j])
        ball = min(range(k), key=lambda j: mall[j])
        if ba != 0: sw_a += 1
        if bb != 0: sw_b += 1
        if ba != 0 and ba == bb: both_same += 1

        d_top6.append(0.5 * ((mb[0] - mb[ba]) + (ma[0] - ma[bb])) / 1000.0)
        b2a = 1 if ma[1] < ma[0] else 0
        b2b = 1 if mb[1] < mb[0] else 0
        d_top2.append(0.5 * ((mb[0] - mb[b2a]) + (ma[0] - ma[b2b])) / 1000.0)
        d_naive.append((mall[0] - mall[ball]) / 1000.0)
        all_w = ca + cb
        d_omni.append(sum((w[0] - min(w)) / 1000.0 for w in all_w) / len(all_w))

        valid100 = [j for j in range(k) if r["wide_gaps_milli"][j] <= 100.0]
        if len(valid100) >= 2:
            g1a = min(valid100, key=lambda j: ma[j])
            g1b = min(valid100, key=lambda j: mb[j])
            d_g100.append(0.5 * ((mb[0] - mb[g1a]) + (ma[0] - ma[g1b])) / 1000.0)
        else:
            d_g100.append(0.0)

        if ba != 0 and ba == bb and (ma[0] - ma[ba]) > 50.0 and (mb[0] - mb[bb]) > 50.0:
            blunders.append((r["seed"], r["locked"], r["rem"], ba, r["wide_gaps_milli"][ba], (ma[0] - ma[ba]) / 1000.0, (mb[0] - mb[bb]) / 1000.0))

    for label, vals in [
        ("Opening Strict N5 (Top-6)", d_top6),
        ("Opening Strict N5 (Top-2)", d_top2),
        ("Opening gap<=100mr (Top-6)", d_g100),
        ("Opening Omniscient (48w)", d_omni),
        ("Opening Naive (biased)", d_naive),
    ]:
        m, lo, hi = boot_ci(vals)
        print(f"  {label:28}: {m:+.4f} [{lo:+.4f}, {hi:+.4f}] r/choice")

    print(f"\nSwitches: splitA={sw_a}/{n} ({100*sw_a/n:.1f}%), splitB={sw_b}/{n} ({100*sw_b/n:.1f}%), both_agree_same={both_same}/{n} ({100*both_same/n:.1f}%)")
    print(f"Confirmed opening blunders (>0.05r in both splits): {len(blunders)}/{n}")
    for b in sorted(blunders, key=lambda x: -(x[5] + x[6])):
        print(f"  seed={b[0]} L={b[1]} rem={b[2]} pick_k={b[3]} wide_gap={b[4]:.1f}mr gainA={b[5]:+.3f}r gainB={b[6]:+.3f}r")


if __name__ == "__main__":
    main()
