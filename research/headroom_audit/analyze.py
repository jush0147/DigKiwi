#!/usr/bin/env python3
"""Independent model-free #212 headroom audit & zero-cost 48-world aggregation analyzer
(pure Python stdlib, 10,000-resample bootstrap 95% CIs)."""
import json
import math
import random
import sys
from pathlib import Path


def mean(xs):
    return sum(xs) / len(xs)


def bootstrap_ci(n, stat_fn, n_boot=10000, seed=20261227):
    rng = random.Random(seed)
    stats = []
    for _ in range(n_boot):
        idx = [rng.randrange(n) for _ in range(n)]
        stats.append(stat_fn(idx))
    stats.sort()
    return stats[int(0.025 * n_boot)], stats[int(0.975 * n_boot)]


def board_gains(rec, T):
    """Return raw G(48), G(24), G(12), split-half(24->24), and base mean Y_0 for one board."""
    key = f"y{T}"
    cands = rec["cands"]
    K = len(cands[0][key])
    assert K == 48
    C = len(cands)
    y0_48 = mean(cands[0][key])
    if C == 1:
        return y0_48, 0.0, 0.0, 0.0, 0.0

    # G(48)
    means_48 = [mean(c[key]) for c in cands]
    g48 = max(means_48) - means_48[0]

    # G(24): 2 halves [0..24], [24..48]
    hA = [mean(c[key][:24]) for c in cands]
    hB = [mean(c[key][24:]) for c in cands]
    g24 = 0.5 * ((max(hA) - hA[0]) + (max(hB) - hB[0]))

    # G(12): 4 quarters
    g12_list = []
    for q in range(4):
        qs = [mean(c[key][12 * q : 12 * (q + 1)]) for c in cands]
        g12_list.append(max(qs) - qs[0])
    g12 = mean(g12_list)

    # Unbiased split-half (24 -> 24, symmetric average of A->B and B->A)
    best_A = max(range(C), key=lambda i: hA[i])
    best_B = max(range(C), key=lambda i: hB[i])
    sh24 = 0.5 * ((hB[best_A] - hB[0]) + (hA[best_B] - hA[0]))

    return y0_48, g48, g24, g12, sh24


def agg_score(c, g, mode):
    """Alternative zero-cost 48-world aggregation scores (higher is better)."""
    cr = c["credits"]
    bonus = c["prefix_bonus"] / 1000.0
    if mode == "stock":
        return c["wide_score"]
    elif mode == "no_prior":
        return mean(cr) / 1000.0
    elif mode == "sqrt":
        # Concave risk-averse: credit^0.5
        return mean([math.sqrt(max(0, x) / 1000.0) for x in cr]) + 0.15 * math.sqrt(max(0.0, bonus))
    elif mode == "log1p":
        return mean([math.log1p(max(0, x) / 500.0) for x in cr]) + 0.15 * math.log1p(max(0.0, bonus * 2.0))
    elif mode == "cvar50":
        # Worst-half 24 worlds mean (CVaR-50%)
        s = sorted(cr)
        return mean(s[:24]) / 1000.0 + 0.15 * bonus
    elif mode == "cvar25":
        # Worst-quarter 12 worlds mean (CVaR-25%)
        s = sorted(cr)
        return mean(s[:12]) / 1000.0 + 0.15 * bonus
    elif mode == "softmin_0.5":
        # Risk-averse exponential penalty on regret r = (1100 - cr)/1000
        return -math.log(mean([math.exp(0.5 * (1100 - x) / 1000.0) for x in cr])) / 0.5 + 0.15 * bonus
    elif mode == "refill_0.025":
        # Opus #212 refill information bonus: +0.025 * (9 - g) when move refills and g < 9
        ref_b = 0.025 * max(0, 9 - g) if c["refills"] else 0.0
        return c["wide_score"] + ref_b
    elif mode == "refill_0.050":
        ref_b = 0.050 * max(0, 9 - g) if c["refills"] else 0.0
        return c["wide_score"] + ref_b
    else:
        raise ValueError(mode)


def analyze_horizon(recs, T):
    N = len(recs)
    key = f"y{T}"
    rows = [board_gains(r, T) for r in recs]
    y0 = [x[0] for x in rows]
    g48 = [x[1] for x in rows]
    g24 = [x[2] for x in rows]
    g12 = [x[3] for x in rows]
    sh24 = [x[4] for x in rows]

    # Per-move rate denominator: mean(Y_0) / T * 1? Wait:
    # A next-move gain of `delta` rows adds `delta` rows per 1 move!
    # The dig rate of `wide_v2_48_net` is `mean(Y_0) / (T + 1)` rows/move (~0.52 rows/move).
    # Wait: in #212, % rate gain = delta_rows_per_move / (digs_per_move)!
    # Let's check: over T+1 = 25 locks, base digs `mean(Y_0)` rows -> rate = mean(Y_0) / (T + 1) rows/move!
    # Wait: if you gain `delta` rows on EVERY move, your rate increases by `delta / rate_per_move`?
    # NO! Hold on: `delta` is the 1-move gain in rows (on 1 move out of ~183 moves in a 100L game)!
    # In a 100L game (~183 moves, rate = 100/183 = 0.546 rows/move):
    # Gaining `delta` rows per move increases rate from `r` to `r + delta`, i.e., relative rate gain = `delta / r`!
    # And pieces/100L saved ≈ `100/r - 100/(r + delta) ≈ (100/r) * (delta/r)` = `183 * (delta/r)`!
    rate_base = mean(y0) / float(T + 1)
    to_pct = lambda d: 100.0 * d / rate_base
    to_pcs = lambda d: (100.0 / rate_base) * (d / rate_base)

    # 1/K linear extrapolation:
    # 2-point (48, 24): G_inf = 2*G(48) - G(24)
    # 3-point OLS on x = [1/48, 1/24, 1/12]: intercept at x=0 is (19*g48 - 2*g24 - 5*g12)/12?
    # Let's compute exact OLS intercept on x = [1/48, 1/24, 1/12]:
    # x_bar = (1+2+4)/(3*48) = 7/144; Sxx = sum((xi-xbar)^2) = 14 / (3 * 48^2)
    # Exact weights for intercept a = sum(w_i y_i) with x = [1, 2, 4]:
    # x_bar = 7/3, dx = [-4/3, -1/3, +5/3], sum(dx^2) = 42/9 = 14/3
    # w_i = 1/3 - x_bar * dx_i / Sxx = 1/3 - (7/3)*dx_i/(14/3) = 1/3 - dx_i/2
    # => w = [1/3 + 2/3, 1/3 + 1/6, 1/3 - 5/6] = [1.0, 0.5, -0.5] -> wait check:
    # 1*1 + 0.5*2 - 0.5*4 = 1+1-2 = 0; 1+0.5-0.5 = 1! YES! EXACT OLS INTERCEPT = G(48) + 0.5*G(24) - 0.5*G(12)!
    ext2 = [2.0 * a - b for a, b in zip(g48, g24)]
    ext3 = [a + 0.5 * b - 0.5 * c for a, b, c in zip(g48, g24, g12)]

    print(f"\n================ MODEL-FREE HEADROOM AUDIT | T={T} LOCKS (N={N}, base_rate={rate_base:.4f} rows/lock) ================")
    print(f"  Avg candidates within 1.0 row: {mean([len(r['cands']) for r in recs]):.2f}  (forced C==1: {sum(1 for r in recs if len(r['cands'])==1)}/{N})")
    for name, arr in [
        ("Raw G(12)  [biased]", g12),
        ("Raw G(24)  [biased]", g24),
        ("Raw G(48)  [biased]", g48),
        ("Split-Half 24->24 [UNBIASED]", sh24),
        ("1/K Extrap (48,24) [2-pt]", ext2),
        ("1/K Extrap (48,24,12) [3-pt]", ext3),
    ]:
        m = mean(arr)
        lo, hi = bootstrap_ci(N, lambda idx: mean([arr[i] for i in idx]))
        print(
            f"  {name:30s}: {m:+.4f} rows [{lo:+.4f}, {hi:+.4f}] | "
            f"{to_pct(m):+.2f}% [{to_pct(lo):+.2f}%, {to_pct(hi):+.2f}%] | "
            f"~{to_pcs(m):+.2f} [{to_pcs(lo):+.2f}, {to_pcs(hi):+.2f}] pcs/100L"
        )

    # Check #212 refill bias directly on g < 9 boards!
    if T == 24:
        print("\n--- Zero-Cost 48-World Aggregation & Refill Bonus Audit (UNBIASED, K=48) ---")
        for mode in ["no_prior", "sqrt", "log1p", "cvar50", "cvar25", "softmin_0.5", "refill_0.025", "refill_0.050"]:
            gains = []
            flips = 0
            for r in recs:
                cands = r["cands"]
                if len(cands) == 1:
                    gains.append(0.0)
                    continue
                best_i = max(range(len(cands)), key=lambda i: agg_score(cands[i], r["g"], mode))
                if best_i != 0:
                    flips += 1
                    gains.append(mean(cands[best_i][key]) - mean(cands[0][key]))
                else:
                    gains.append(0.0)
            m = mean(gains)
            lo, hi = bootstrap_ci(N, lambda idx: mean([gains[i] for i in idx]))
            print(
                f"  {mode:14s}: flips={flips:3d}/{N} ({100*flips/N:4.1f}%) | "
                f"gain={m:+.4f} [{lo:+.4f}, {hi:+.4f}] rows | "
                f"{to_pct(m):+.2f}% [{to_pct(lo):+.2f}%, {to_pct(hi):+.2f}%]"
            )


def main():
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("research/headroom_audit/results/headroom_21.jsonl")
    recs = [json.loads(l) for l in path.open() if l.strip()]
    tot_cands = sum(len(r["cands"]) for r in recs)
    tot_dead = sum(c["dead"] for r in recs for c in r["cands"])
    K = len(recs[0]["cands"][0]["y24"])
    print(f"Loaded {len(recs)} boards ({tot_cands} candidates, K={K}) from {path}")
    print(f"Overflow/dead rollouts: {tot_dead}/{tot_cands*K} ({100*tot_dead/(tot_cands*K):.3f}%)")
    analyze_horizon(recs, 24)
    analyze_horizon(recs, 16)


if __name__ == "__main__":
    main()
