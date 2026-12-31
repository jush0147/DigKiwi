#!/usr/bin/env python3
"""Analyze unbiased split-half CRN decomposition of Strict Next-5 vs Next-6 vs Omniscient gap."""
import json
import random
import sys
from collections import defaultdict

PACE = 0.535
RATE = 183.2


def boot_ci(vals, n_boot=10000, seed=42):
    n = len(vals)
    mean = sum(vals) / n
    rng = random.Random(seed)
    bs = []
    for _ in range(n_boot):
        s = 0.0
        for _ in range(n):
            s += vals[rng.randrange(n)]
        bs.append(s / n)
    bs.sort()
    return mean, bs[int(0.025 * n_boot)], bs[int(0.975 * n_boot)]


def mean_cols(mat):
    m = len(mat)
    k = len(mat[0])
    return [sum(mat[w][j] for w in range(m)) / m for j in range(k)]


def next6_cv_gain(costs_sel, q7_sel, costs_eval, q7_eval):
    """Unbiased split-half gain when selecting best move separately for each first unseen piece q7."""
    k = len(costs_sel[0])
    by_q_sel = defaultdict(list)
    for row, q in zip(costs_sel, q7_sel):
        by_q_sel[q].append(row)
    best_by_q = {}
    for q, rows in by_q_sel.items():
        means = [sum(r[j] for r in rows) / len(rows) for j in range(k)]
        best_by_q[q] = min(range(k), key=lambda j: means[j])

    gains = []
    for row, q in zip(costs_eval, q7_eval):
        if q in best_by_q:
            pick = best_by_q[q]
            gains.append((row[0] - row[pick]) / 1000.0)
    return sum(gains) / len(gains) if gains else 0.0


def main():
    paths = sys.argv[1:]
    recs = []
    for p in paths:
        with open(p) as f:
            for line in f:
                if line.strip():
                    recs.append(json.loads(line))
    n = len(recs)
    tot_mid = sum(r["mid_locks"] for r in recs)
    tot_ch = sum(r["mid_choice"] for r in recs)
    p_choice = tot_ch / tot_mid
    tot_ov = sum(r["ov_a"] + r["ov_b"] for r in recs)
    tot_rollouts = sum((len(r["costs_a"]) + len(r["costs_b"])) * r["k"] for r in recs)
    avg_k = sum(r["k"] for r in recs) / n
    avg_eval_s = sum(r["eval_ms"] for r in recs) / n / 1000.0

    print(f"Loaded N={n} independent blind games | avg K={avg_k:.2f} | p_choice={tot_ch}/{tot_mid} ({100*p_choice:.2f}%)")
    print(f"Total CRN rollouts={tot_rollouts:,} | overflows={tot_ov} | mean eval={avg_eval_s:.2f}s/board")

    d_n5 = []      # Unbiased split-half Strict Next-5 (rows on choice board)
    d_n5_top2 = [] # Unbiased split-half Strict Next-5 restricted to Top-2
    d_n6 = []      # Unbiased split-half Next-6 (1 extra piece)
    d_omni = []    # Omniscient 1-step (mean over all 48 worlds)
    d_naive = []   # Biased in-sample max (to show Winner's Curse size!)
    switches_a = 0
    switches_b = 0
    both_agree_switch = 0
    confirmed_blunders = []

    for r in recs:
        ca, cb = r["costs_a"], r["costs_b"]
        qa, qb = r["q7_a"], r["q7_b"]
        k = r["k"]
        ma = mean_cols(ca)
        mb = mean_cols(cb)
        mall = [0.5 * (ma[j] + mb[j]) for j in range(k)]

        best_a = min(range(k), key=lambda j: ma[j])
        best_b = min(range(k), key=lambda j: mb[j])
        best_all = min(range(k), key=lambda j: mall[j])

        if best_a != 0:
            switches_a += 1
        if best_b != 0:
            switches_b += 1
        if best_a != 0 and best_a == best_b:
            both_agree_switch += 1

        # Split-half unbiased Strict Next-5
        g_ab = (mb[0] - mb[best_a]) / 1000.0
        g_ba = (ma[0] - ma[best_b]) / 1000.0
        g_n5 = 0.5 * (g_ab + g_ba)
        d_n5.append(g_n5)

        # Top-2 only
        b2a = 1 if ma[1] < ma[0] else 0
        b2b = 1 if mb[1] < mb[0] else 0
        d_n5_top2.append(0.5 * ((mb[0] - mb[b2a]) + (ma[0] - ma[b2b])) / 1000.0)

        # Biased in-sample
        d_naive.append((mall[0] - mall[best_all]) / 1000.0)

        # Unbiased split-half Next-6
        g6_ab = next6_cv_gain(ca, qa, cb, qb)
        g6_ba = next6_cv_gain(cb, qb, ca, qa)
        d_n6.append(0.5 * (g6_ab + g6_ba))

        # Omniscient 1-step across all 48 worlds
        all_w = ca + cb
        g_om = sum((w[0] - min(w)) / 1000.0 for w in all_w) / len(all_w)
        d_omni.append(g_om)

        # Track confirmed blunders (both splits agree same non-0 move beats 0 by >0.05r)
        if best_a != 0 and best_a == best_b and (ma[0] - ma[best_a]) > 50.0 and (mb[0] - mb[best_b]) > 50.0:
            confirmed_blunders.append((
                r["seed"], r["rem"], best_a,
                r["wide_gaps_milli"][best_a],
                (ma[0] - ma[best_a]) / 1000.0,
                (mb[0] - mb[best_b]) / 1000.0,
            ))

    def show(label, vals):
        m, lo, hi = boot_ci(vals)
        pct = [100.0 * x * p_choice / PACE for x in (m, lo, hi)]
        pcs = [RATE * (1.0 - 1.0 / (1.0 + p / 100.0)) for p in pct]
        print(
            f"  {label:24}: {m:+.4f} [{lo:+.4f}, {hi:+.4f}] r/choice | "
            f"full-game {pct[0]:+.3f}% [{pct[1]:+.3f}%, {pct[2]:+.3f}%] | "
            f"100L equiv {-pcs[0]:+.2f} [{-pcs[2]:+.2f}, {-pcs[1]:+.2f}] pcs"
        )
        return m

    print("\n=== Unbiased Split-Half 1-Step Gap Decomposition ===")
    m_n5 = show("Strict Next-5 (Top-6)", d_n5)
    show("Strict Next-5 (Top-2)", d_n5_top2)
    m_n6 = show("Next-6 (1 extra piece)", d_n6)
    m_om = show("Omniscient (48w full)", d_omni)
    show("Naive in-sample (biased)", d_naive)

    # Bootstrapped ratio of Decision Share = Next-5 / Omniscient
    rng = random.Random(42)
    ratios = []
    for _ in range(10000):
        s_n5 = 0.0
        s_om = 0.0
        for _ in range(n):
            idx = rng.randrange(n)
            s_n5 += d_n5[idx]
            s_om += d_omni[idx]
        ratios.append(100.0 * s_n5 / s_om)
    ratios.sort()
    dec_share = 100.0 * m_n5 / m_om
    print(f"\n=== Decomposition Shares (of Omniscient 1-Step Gap = {m_om:.4f} r/choice) ===")
    print(f"  Strict Next-5 Decision Error : {dec_share:+.2f}% [{ratios[250]:+.2f}%, {ratios[9750]:+.2f}%]")
    print(f"  Irreducible Hidden-Info Cost : {100.0 - dec_share:+.2f}% [{100.0 - ratios[9750]:+.2f}%, {100.0 - ratios[250]:+.2f}%]")
    print(f"  1-Extra-Piece (Next-6 - N5)  : {m_n6 - m_n5:+.4f} r/choice ({100.0*(m_n6 - m_n5)/m_om:+.2f}% of omni gap)")
    print(f"\nSwitch rates: splitA={switches_a}/{n} ({100*switches_a/n:.1f}%), splitB={switches_b}/{n} ({100*switches_b/n:.1f}%), both_agree_same={both_agree_switch}/{n} ({100*both_agree_switch/n:.1f}%)")
    print(f"Confirmed blunders (both splits agree >0.05r): {len(confirmed_blunders)}/{n}")
    for b in sorted(confirmed_blunders, key=lambda x: -(x[4] + x[5])):
        print(f"  seed={b[0]} rem={b[1]} pick_k={b[2]} wide_gap={b[3]:.1f}mr gainA={b[4]:+.3f}r gainB={b[5]:+.3f}r")


if __name__ == "__main__":
    main()
