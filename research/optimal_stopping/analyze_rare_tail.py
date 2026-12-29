#!/usr/bin/env python3
"""
Analyze Prong 1 (768 fresh OS-random native stopped games) and Prong 2 (G independent
unbiased Feynman-Kac SMC splitting groups) for #322 frozen Soft-Bound at T in {165, 161, 156}.
Pure Python stdlib.
"""
import csv
import glob
import json
import math
import random
import sys
from collections import defaultdict

SMC_TARGETS = [165, 161, 156]
SMC_C0S = [4, 8, 12, 16, 20]
MU_REF = 183.054  # Opus sel_6048 population mean of V2 Wide 48 Net


def boot_ci(fn, n_boot=10000, seed=20261229):
    rng = random.Random(seed)
    vals = [fn(rng) for _ in range(n_boot)]
    vals.sort()
    return vals[int(0.025 * n_boot)], vals[int(0.975 * n_boot)]


def load_stopped(path):
    dig, lck, fin, top = [], [], 0, 0
    with open(path) as f:
        for r in csv.DictReader(f):
            dig.append(int(r["tau_dig"]))
            lck.append(int(r["tau_lock"]))
            fin += int(r["finished"])
            top += int(r["topout"])
    return dig, lck, fin, top


def mean_se(xs):
    n = len(xs)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return m, sd / math.sqrt(n)


def main():
    dp_data = json.load(open("research/optimal_stopping/frozen_dp_64.json"))

    # 1. Load Prong 1 (stopped runs, c0=8)
    stopped = {}
    print("=== PRONG 1: N=256 FRESH OS-RANDOM NATIVE STOPPED GAMES (c0=8) ===")
    for T in SMC_TARGETS:
        p = f"research/optimal_stopping/rare_tail/stopped_T{T}_c8.csv"
        dig, lck, fin, top = load_stopped(p)
        md, sed = mean_se(dig)
        ml, sel = mean_se(lck)
        dp_pred = dp_data["dp"][str(T)]["8"]["cost"]["e_tau_dp"]
        stopped[T] = {"dig": dig, "lck": lck, "md": md, "ml": ml}
        print(
            f"  T={T}: N={len(dig)}, topouts={top}, finished={fin} | "
            f"DP-Cost(dig) E[tau]={md:.2f} +/- {sed:.2f} (DP pred={dp_pred:.2f}) | "
            f"DP-Cost(lock) E[tau]={ml:.2f} +/- {sel:.2f}"
        )

    # 2. Load Prong 2 (SMC groups & winners)
    sum_files = sorted(glob.glob("research/optimal_stopping/rare_tail/smc_b*_sum.csv"))
    win_files = sorted(glob.glob("research/optimal_stopping/rare_tail/smc_b*_win.csv"))
    groups = []
    group_map = {}
    for sf in sum_files:
        with open(sf) as f:
            for r in csv.DictReader(f):
                gseed = int(r["group_seed"])
                g = {
                    "group_seed": gseed,
                    "min_ess": float(r["min_ess"]),
                    "final_families": int(r["final_families"]),
                    "hits_165": int(r["hits_165"]),
                    "hits_161": int(r["hits_161"]),
                    "hits_156": int(r["hits_156"]),
                    "winners": [],
                }
                groups.append(g)
                group_map[gseed] = g

    for wf in win_files:
        with open(wf) as f:
            for r in csv.DictReader(f):
                gseed = int(r["group_seed"])
                group_map[gseed]["winners"].append(
                    (int(r["finish_lock"]), float(r["mass"]), int(r["violated_mask"]))
                )

    G = len(groups)
    print(f"\n=== PRONG 2: UNBIASED FEYNMAN-KAC SMC SPLITTING (G={G} independent groups) ===")
    tot_hits = {
        165: sum(g["hits_165"] for g in groups),
        161: sum(g["hits_161"] for g in groups),
        156: sum(g["hits_156"] for g in groups),
    }
    print(
        f"  Total god-run particles: <=165: {tot_hits[165]}, <=161: {tot_hits[161]}, <=156: {tot_hits[156]}"
    )
    print(
        f"  Group min_ess mean={sum(g['min_ess'] for g in groups)/G:.2f}, "
        f"final_families mean={sum(g['final_families'] for g in groups)/G:.2f}"
    )

    for ti, T in enumerate(SMC_TARGETS):
        p_full_g = [sum(m for fl, m, _ in g["winners"] if fl <= T) for g in groups]
        sum_pf = sum(p_full_g)
        if sum_pf <= 0.0:
            print(f"\n--- Target T={T}: 0 hits across {G} groups ---")
            continue
        mean_pf = sum_pf / G
        g_ess = (sum_pf * sum_pf) / sum(x * x for x in p_full_g)
        nz_g = sum(1 for x in p_full_g if x > 0.0)
        lo_pf, hi_pf = boot_ci(lambda rng: sum(p_full_g[rng.randrange(G)] for _ in range(G)) / G)
        print(
            f"\n--- Target T={T} (hits={tot_hits[T]} across {nz_g}/{G} groups, group ESS={g_ess:.1f}/{G}) ---"
        )
        print(f"  Unbiased P_full(N <= {T}) = {mean_pf:.3e} [{lo_pf:.3e}, {hi_pf:.3e}]")

        for ci, c0 in enumerate(SMC_C0S):
            idx = ti * 5 + ci
            bit_dig = 1 << idx
            bit_lck = 1 << (15 + idx)
            bit_pac = 1 << (30 + idx)

            p_dig_g = [sum(m for fl, m, vm in g["winners"] if fl <= T and (vm & bit_dig) == 0) for g in groups]
            p_lck_g = [sum(m for fl, m, vm in g["winners"] if fl <= T and (vm & bit_lck) == 0) for g in groups]
            p_pac_g = [sum(m for fl, m, vm in g["winners"] if fl <= T and (vm & bit_pac) == 0) for g in groups]

            ret_dig = sum(p_dig_g) / sum_pf
            ret_lck = sum(p_lck_g) / sum_pf
            ret_pac = sum(p_pac_g) / sum_pf

            lo_rd, hi_rd = boot_ci(
                lambda rng: (lambda ids: sum(p_dig_g[i] for i in ids) / max(1e-30, sum(p_full_g[i] for i in ids)))([rng.randrange(G) for _ in range(G)])
            )
            lo_rl, hi_rl = boot_ci(
                lambda rng: (lambda ids: sum(p_lck_g[i] for i in ids) / max(1e-30, sum(p_full_g[i] for i in ids)))([rng.randrange(G) for _ in range(G)])
            )
            lo_rp, hi_rp = boot_ci(
                lambda rng: (lambda ids: sum(p_pac_g[i] for i in ids) / max(1e-30, sum(p_full_g[i] for i in ids)))([rng.randrange(G) for _ in range(G)])
            )
            dp_ret = dp_data["dp"][str(T)][str(c0)]["cost"]["retention_dp"]
            dp_mult = dp_data["dp"][str(T)][str(c0)]["cost"]["mult_dp"]

            if c0 == 8:
                dig_taus = stopped[T]["dig"]
                lck_taus = stopped[T]["lck"]
                nb = len(dig_taus)
                mult_dig = ret_dig * (c0 + MU_REF) / (c0 + stopped[T]["md"])
                mult_lck = ret_lck * (c0 + MU_REF) / (c0 + stopped[T]["ml"])
                lo_md, hi_md = boot_ci(
                    lambda rng: (
                        (lambda ig, ib: (sum(p_dig_g[i] for i in ig) / max(1e-30, sum(p_full_g[i] for i in ig)))
                         * (c0 + MU_REF) / (c0 + sum(dig_taus[j] for j in ib) / nb))
                        ([rng.randrange(G) for _ in range(G)], [rng.randrange(nb) for _ in range(nb)])
                    )
                )
                lo_ml, hi_ml = boot_ci(
                    lambda rng: (
                        (lambda ig, ib: (sum(p_lck_g[i] for i in ig) / max(1e-30, sum(p_full_g[i] for i in ig)))
                         * (c0 + MU_REF) / (c0 + sum(lck_taus[j] for j in ib) / nb))
                        ([rng.randrange(G) for _ in range(G)], [rng.randrange(nb) for _ in range(nb)])
                    )
                )
                print(
                    f"  c0={c0:2d} (PRIMARY): "
                    f"DP-Cost(dig) ret={100*ret_dig:.1f}% [{100*lo_rd:.1f}, {100*hi_rd:.1f}] (DP={100*dp_ret:.1f}%) "
                    f"=> REAL MULT = {mult_dig:.2f}x [{lo_md:.2f}, {hi_md:.2f}] (DP={dp_mult:.2f}x)"
                )
                print(
                    f"                   "
                    f"DP-Cost(lck) ret={100*ret_lck:.1f}% [{100*lo_rl:.1f}, {100*hi_rl:.1f}] "
                    f"=> REAL MULT = {mult_lck:.2f}x [{lo_ml:.2f}, {hi_ml:.2f}]"
                )
                print(
                    f"                   "
                    f"DP-Pace(d1)  ret={100*ret_pac:.1f}% [{100*lo_rp:.1f}, {100*hi_rp:.1f}]"
                )
            else:
                print(
                    f"  c0={c0:2d}: ret DP-Cost(dig)={100*ret_dig:.1f}% [{100*lo_rd:.1f},{100*hi_rd:.1f}] (DP={100*dp_ret:.1f}%) | "
                    f"DP-Cost(lck)={100*ret_lck:.1f}% | DP-Pace(d1)={100*ret_pac:.1f}%"
                )


if __name__ == "__main__":
    main()
