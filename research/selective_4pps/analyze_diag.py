#!/usr/bin/env python3
"""Pure-stdlib analysis for Phase 1 selective 4-PPS rollout diagnostic."""
import csv
import math
import random
import sys
from collections import defaultdict

VERIFIERS = [
    "V1_1step_16w_4pps",
    "V2_2step_16w_4pps",
    "V3_4step_12w_4pps",
    "V4_4step_8w_med_4pps",
    "V5_2step_12w_str_4pps",
]


def pearson(xs, ys):
    n = len(xs)
    mx = sum(xs) / n
    my = sum(ys) / n
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    dx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    dy = math.sqrt(sum((y - my) ** 2 for y in ys))
    return num / (dx * dy) if dx > 0 and dy > 0 else 0.0


def quantiles(vals):
    s = sorted(vals)
    n = len(s)
    mean = sum(s) / n
    p95 = s[min(n - 1, int(0.95 * n))]
    mx = s[-1]
    return mean, p95, mx


def cluster_boot_ci(game_gains, n_boot=5000, seed=42):
    rng = random.Random(seed)
    games = list(game_gains.values())
    g = len(games)
    all_vals = [v for vals in games for v in vals]
    obs = sum(all_vals) / len(all_vals)
    boots = []
    for _ in range(n_boot):
        tot = 0.0
        cnt = 0
        for _ in range(g):
            vals = games[rng.randrange(g)]
            tot += sum(vals)
            cnt += len(vals)
        boots.append(tot / cnt)
    boots.sort()
    lo = boots[int(0.025 * n_boot)]
    hi = boots[int(0.975 * n_boot)]
    se = math.sqrt(sum((b - obs) ** 2 for b in boots) / n_boot)
    return obs, se, lo, hi


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "research/selective_4pps/diag_120.csv"
    rows = []
    with open(path) as f:
        for r in csv.DictReader(f):
            d = {k: float(v) for k, v in r.items()}
            d["seed"] = int(r["seed"])
            rows.append(d)

    n = len(rows)
    seeds = sorted({r["seed"] for r in rows})
    print(f"Loaded N = {n} close-gap mid-game boards across {len(seeds)} games")
    base_ms = [r["base_ms"] for r in rows]
    bm, bp95, bmx = quantiles(base_ms)
    print(f"Base Funnel-192 latency: mean={bm:.1f}ms, p95={bp95:.1f}ms, max={bmx:.1f}ms")

    refA = [r["RefA_diff"] for r in rows]
    refB = [r["RefB_diff"] for r in rows]
    ref = [0.5 * (a + b) for a, b in zip(refA, refB)]
    gap = [r["gap_milli"] for r in rows]
    print(f"\nReference (32w 4-step strong CRN): RefA vs RefB r = {pearson(refA, refB):+.4f}")
    print(f"  Mean(Ref) = {sum(ref)/n:+.1f} mrow, Mean(gap) = {sum(gap)/n:+.1f} mrow")
    print(f"  Ref < 0 (m2 beats m1): {sum(1 for x in ref if x < 0)}/{n} ({100*sum(1 for x in ref if x < 0)/n:.1f}%)")
    print(f"  RefA ms mean={sum(r['RefA_ms'] for r in rows)/n:.1f}ms, ovf={int(sum(r['RefA_ovf']+r['RefB_ovf'] for r in rows))}")

    # Cross-half unbiased ceiling for 16w strong RefA <-> RefB
    best_ref_gain = -1e9
    best_ref_params = None
    for alpha in [0.0, 0.25, 0.5, 0.75, 1.0, 1.5, 2.0]:
        for beta in [0.0, 25.0, 50.0, 75.0, 100.0, 150.0]:
            gains = []
            sw = 0
            for a, b, g in zip(refA, refB, gap):
                # Switch using A, evaluate on B, and vice versa
                g1 = -b if (a + alpha * g < -beta) else 0.0
                g2 = -a if (b + alpha * g < -beta) else 0.0
                sw += int(a + alpha * g < -beta) + int(b + alpha * g < -beta)
                gains.append(0.5 * (g1 + g2))
            m = sum(gains) / n
            if m > best_ref_gain:
                best_ref_gain = m
                best_ref_params = (alpha, beta, sw / (2.0 * n))
    print(
        f"  Cross-half 16w Ref ceiling: {best_ref_gain:+.1f} mrow/board "
        f"(switch={100*best_ref_params[2]:.1f}%, alpha={best_ref_params[0]}, beta={best_ref_params[1]})"
    )

    print("\n=== 4-PPS Candidate Verifiers (LOGO-CV vs independent 32w Ref) ===")
    print(
        f"{'Verifier':<22} {'VerMs(m/95/mx)':<18} {'Tot>250':<8} {'Ovf':<4} "
        f"{'r(V,Ref)':<9} {'Sw%':<6} {'LOGO Gain (mrow) [95% CI]':<30} {'%Ref'}"
    )
    grid = [(a, b) for a in [0.0, 0.25, 0.5, 0.75, 1.0, 1.5, 2.0] for b in [0.0, 25.0, 50.0, 75.0, 100.0, 150.0]]

    for name in VERIFIERS:
        vdiff = [r[f"{name}_diff"] for r in rows]
        vms = [r[f"{name}_ms"] for r in rows]
        tot = [r["base_ms"] + r[f"{name}_ms"] for r in rows]
        ovf = int(sum(r[f"{name}_ovf"] for r in rows))
        vm, vp95, vmx = quantiles(vms)
        over250 = sum(1 for t in tot if t > 250.0)
        corr = pearson(vdiff, ref)

        # Leave-one-game-out CV for (alpha, beta)
        game_gains = defaultdict(list)
        switches = 0
        for held_seed in seeds:
            train_idx = [i for i, r in enumerate(rows) if r["seed"] != held_seed]
            test_idx = [i for i, r in enumerate(rows) if r["seed"] == held_seed]
            best_ab = (0.0, 0.0)
            best_tr = -1e9
            for a, b in grid:
                tr = sum(-ref[i] for i in train_idx if (vdiff[i] + a * gap[i] < -b)) / len(train_idx)
                if tr > best_tr:
                    best_tr = tr
                    best_ab = (a, b)
            a, b = best_ab
            for i in test_idx:
                sw = vdiff[i] + a * gap[i] < -b
                switches += int(sw)
                game_gains[held_seed].append(-ref[i] if sw else 0.0)

        obs, se, lo, hi = cluster_boot_ci(game_gains)
        pct = 100.0 * obs / best_ref_gain if best_ref_gain > 0 else 0.0
        print(
            f"{name:<22} {vm:5.1f}/{vp95:5.1f}/{vmx:5.1f}  {over250:>3}/{n:<3}  {ovf:<4} "
            f"{corr:>+7.4f}  {100*switches/n:4.1f}%  {obs:>+6.1f} ± {se:4.1f} [{lo:>+6.1f}, {hi:>+6.1f}]  {pct:5.1f}%"
        )

    # Also check fixed rule (no tuning: switch iff V_diff + 0.5 * gap < -50)
    print("\n=== Zero-Tuning Fixed Rule: switch iff V_diff + 0.5 * gap < -50 mrow ===")
    for name in VERIFIERS:
        vdiff = [r[f"{name}_diff"] for r in rows]
        game_gains = defaultdict(list)
        switches = 0
        for i, r in enumerate(rows):
            sw = vdiff[i] + 0.5 * gap[i] < -50.0
            switches += int(sw)
            game_gains[r["seed"]].append(-ref[i] if sw else 0.0)
        obs, se, lo, hi = cluster_boot_ci(game_gains)
        print(f"  {name:<22} Sw={100*switches/n:4.1f}%  Gain = {obs:>+6.1f} ± {se:4.1f} [{lo:>+6.1f}, {hi:>+6.1f}] mrow")


if __name__ == "__main__":
    main()
