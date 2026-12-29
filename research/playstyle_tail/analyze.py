#!/usr/bin/env python3
"""Analyze Part 1 (Full-Trajectory Playstyles) and Part 2 (All-Legal-Moves Split-Half Audit)."""
import collections
import csv
import math
import random
import sys


def exp_tail_score(locks, theta):
    """Lower is better (equivalent lock count under exp(-theta * L) weighting)."""
    m = min(locks)
    mean_exp = sum(math.exp(-theta * (x - m)) for x in locks) / len(locks)
    return m - math.log(mean_exp) / theta


def analyze_full100l(paths):
    rows = []
    for p in paths:
        with open(p, newline="") as f:
            for r in csv.DictReader(f):
                rows.append(
                    {
                        "seed": int(r["seed"]),
                        "arm": r["arm"],
                        "locks": int(r["locks"]),
                        "top_out": int(r["top_out"]),
                        "cap_cells": float(r["mean_cap_cells"]),
                        "cap_h": float(r["mean_cap_h"]),
                        "mean_g": float(r["mean_g"]),
                        "frac_g3": float(r["frac_g_le_3"]),
                        "ms": float(r["total_ms"]),
                    }
                )
    by_arm = collections.defaultdict(dict)
    for r in rows:
        by_arm[r["arm"]][r["seed"]] = r

    arms = ["shipped", "clean_cap", "greedy_dig", "lse_167", "refill_info"]
    arms = [a for a in arms if a in by_arm]
    common_seeds = sorted(set.intersection(*(set(by_arm[a].keys()) for a in arms)))
    n = len(common_seeds)
    print(f"=== PART 1: Full 100L Playstyle Audit (N={n} paired CRN games) ===\n")

    print(
        f"{'Arm':12s} {'Mean':>7s} {'SD':>6s} {'Min':>4s} {'<=175':>5s} {'<=170':>5s} "
        f"{'TopOut':>6s} {'CapCell':>7s} {'CapH':>5s} {'MeanG':>5s} {'g<=3%':>6s} {'ms/gm':>6s}"
    )
    for a in arms:
        rs = [by_arm[a][s] for s in common_seeds]
        ls = [r["locks"] for r in rs]
        mu = sum(ls) / n
        sd = math.sqrt(sum((x - mu) ** 2 for x in ls) / (n - 1)) if n > 1 else 0.0
        print(
            f"{a:12s} {mu:7.2f} {sd:6.2f} {min(ls):4d} "
            f"{sum(1 for x in ls if x <= 175):5d} {sum(1 for x in ls if x <= 170):5d} "
            f"{sum(r['top_out'] for r in rs):6d} "
            f"{sum(r['cap_cells'] for r in rs)/n:7.2f} "
            f"{sum(r['cap_h'] for r in rs)/n:5.2f} "
            f"{sum(r['mean_g'] for r in rs)/n:5.2f} "
            f"{100*sum(r['frac_g3'] for r in rs)/n:5.1f}% "
            f"{sum(r['ms'] for r in rs)/n:6.0f}"
        )

    print("\n--- Paired vs shipped (10,000-resample bootstrap 95% CI) ---")
    base_l = [by_arm["shipped"][s]["locks"] for s in common_seeds]
    rng = random.Random(20261229)
    for a in arms:
        if a == "shipped":
            continue
        alt_l = [by_arm[a][s]["locks"] for s in common_seeds]
        diffs = [alt_l[i] - base_l[i] for i in range(n)]
        mu_d = sum(diffs) / n
        w = sum(1 for d in diffs if d < 0)
        l = sum(1 for d in diffs if d > 0)
        t = sum(1 for d in diffs if d == 0)
        # Paired bootstrap for mean diff, SD diff, and tail scores (theta=0.25, 0.40)
        b_mu, b_sd, b_t25, b_t40 = [], [], [], []
        for _ in range(10000):
            idx = [rng.randrange(n) for _ in range(n)]
            sb = [base_l[i] for i in idx]
            sa = [alt_l[i] for i in idx]
            mb = sum(sb) / n
            ma = sum(sa) / n
            b_mu.append(ma - mb)
            sdb = math.sqrt(sum((x - mb) ** 2 for x in sb) / (n - 1))
            sda = math.sqrt(sum((x - ma) ** 2 for x in sa) / (n - 1))
            b_sd.append(sda - sdb)
            b_t25.append(exp_tail_score(sa, 0.25) - exp_tail_score(sb, 0.25))
            b_t40.append(exp_tail_score(sa, 0.40) - exp_tail_score(sb, 0.40))
        b_mu.sort()
        b_sd.sort()
        b_t25.sort()
        b_t40.sort()
        dt25 = exp_tail_score(alt_l, 0.25) - exp_tail_score(base_l, 0.25)
        dt40 = exp_tail_score(alt_l, 0.40) - exp_tail_score(base_l, 0.40)
        sd_diff = (
            math.sqrt(sum((x - sum(alt_l) / n) ** 2 for x in alt_l) / (n - 1))
            - math.sqrt(sum((x - sum(base_l) / n) ** 2 for x in base_l) / (n - 1))
        )
        print(
            f"{a:12s}: ΔMean={mu_d:+6.2f} [{b_mu[250]:+6.2f}, {b_mu[9750]:+6.2f}]  "
            f"ΔSD={sd_diff:+5.2f} [{b_sd[250]:+5.2f}, {b_sd[9750]:+5.2f}]  "
            f"ΔTail(0.25)={dt25:+5.2f} [{b_t25[250]:+5.2f}, {b_t25[9750]:+5.2f}]  "
            f"ΔTail(0.40)={dt40:+5.2f} [{b_t40[250]:+5.2f}, {b_t40[9750]:+5.2f}]  "
            f"W/L/T={w}/{l}/{t}"
        )


def score_move(vals, theta):
    """Higher is better (rows of progress). theta=0 -> mean, theta>0 -> LSE tail value."""
    if theta == 0.0:
        return sum(vals) / len(vals)
    m = max(vals)
    return m + math.log(sum(math.exp(theta * (v - m)) for v in vals) / len(vals)) / theta


def analyze_allmoves(paths):
    # board_idx -> rank -> (gap, {future_idx: progress})
    boards = collections.defaultdict(lambda: collections.defaultdict(lambda: [0.0, {}]))
    for p in paths:
        with open(p, newline="") as f:
            for r in csv.DictReader(f):
                b = int(r["seed"])
                rk = int(r["rank"])
                boards[b][rk][0] = float(r["gap_rows"])
                boards[b][rk][1][int(r["future_idx"])] = float(r["progress"])

    b_keys = sorted(boards.keys())
    nb = len(b_keys)
    ks = [len(boards[b]) for b in b_keys]
    print(f"\n=== PART 2: All-Legal-Moves Split-Half Ceiling Audit (N={nb} boards, mean K={sum(ks)/nb:.1f} moves) ===\n")

    subsets = [
        ("Top-6 & <=1.0r (#335)", lambda rk, gap: rk < 6 and gap <= 1.0),
        ("All & <=1.0r", lambda rk, gap: gap <= 1.0),
        ("Top-12 (any gap)", lambda rk, gap: rk < 12),
        ("ALL legal moves", lambda rk, gap: True),
    ]

    for label, theta in [("Mean-Pace (θ=0.00)", 0.0), ("Tail-156 (θ=1.67)", 1.67)]:
        print(f"--- Objective: {label} ---")
        gains_by_sub = {name: [] for name, _ in subsets}
        outside_top6_picks = 0
        total_halves = 0
        for b in b_keys:
            mvs = boards[b]
            futs = sorted(mvs[0][1].keys())
            half = len(futs) // 2
            halves = [(futs[:half], futs[half:]), (futs[half:], futs[:half])]
            for name, pred in subsets:
                cands = [rk for rk, (gap, _) in mvs.items() if pred(rk, gap)]
                if 0 not in cands:
                    cands.append(0)
                cv_vals = []
                for sel_f, eval_f in halves:
                    best_rk = max(cands, key=lambda rk: score_move([mvs[rk][1][fi] for fi in sel_f], theta))
                    v_best = score_move([mvs[best_rk][1][fi] for fi in eval_f], theta)
                    v_r0 = score_move([mvs[0][1][fi] for fi in eval_f], theta)
                    cv_vals.append(v_best - v_r0)
                    if name == "ALL legal moves":
                        total_halves += 1
                        if best_rk >= 6 or mvs[best_rk][0] > 1.0:
                            outside_top6_picks += 1
                gains_by_sub[name].append(sum(cv_vals) / len(cv_vals))

        rng = random.Random(20261229)
        all_mean = sum(gains_by_sub["ALL legal moves"]) / nb
        for name, _ in subsets:
            gs = gains_by_sub[name]
            mu = sum(gs) / nb
            boot = sorted(
                sum(gs[rng.randrange(nb)] for _ in range(nb)) / nb for _ in range(10000)
            )
            pct_lock = 100.0 * mu / 0.535
            lo_pct = 100.0 * boot[250] / 0.535
            hi_pct = 100.0 * boot[9750] / 0.535
            share = 100.0 * mu / all_mean if all_mean > 1e-9 else float("nan")
            print(
                f"  {name:22s}: Δ={mu:+.4f} rows ({pct_lock:+5.2f}% [{lo_pct:+5.2f}%, {hi_pct:+5.2f}%] of 1 lock)  "
                f"share_of_ALL={share:5.1f}%"
            )
        # Direct paired diff: ALL legal moves minus Top-6 & <=1.0r
        diff_out = [
            gains_by_sub["ALL legal moves"][i] - gains_by_sub["Top-6 & <=1.0r (#335)"][i]
            for i in range(nb)
        ]
        mu_o = sum(diff_out) / nb
        bo = sorted(
            sum(diff_out[rng.randrange(nb)] for _ in range(nb)) / nb for _ in range(10000)
        )
        print(
            f"  Extra outside #335    : Δ={mu_o:+.4f} rows ({100*mu_o/0.535:+5.2f}% "
            f"[{100*bo[250]/0.535:+5.2f}%, {100*bo[9750]/0.535:+5.2f}%])  "
            f"picked_outside={outside_top6_picks}/{total_halves} ({100*outside_top6_picks/total_halves:.1f}%)\n"
        )


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "full100l":
        analyze_full100l(sys.argv[2:])
    elif mode == "allmoves":
        analyze_allmoves(sys.argv[2:])
    else:
        raise SystemExit("usage: analyze.py [full100l|allmoves] <csv...>")
