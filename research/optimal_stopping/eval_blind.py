#!/usr/bin/env python3
"""
Frozen Out-of-Sample Blind Evaluation & Bootstrap Analysis for Optimal Stopping (Soft-Bound).
Evaluates frozen_dp_64.json (commit 467e7c1) on:
  - Part A: 32 untouched real <=170 god-run trajectories (exact empirical retention)
  - Part B: 64 fresh OS-random full 100L trajectories (exact empirical E[tau] & paired T=175)
Pure Python stdlib.
"""
import csv
import gzip
import json
import math
import random
import sys
from solve_dp import load_data


def open_maybe_gz(path):
    if path.endswith(".gz"):
        return gzip.open(path, "rt")
    return open(path, "r")


def load_data_gz(sum_paths, trace_paths):
    games = {}
    for p in sum_paths:
        with open_maybe_gz(p) as f:
            for r in csv.DictReader(f):
                s = int(r["seed"])
                games[s] = {
                    "seed": s,
                    "locks": int(r["locks"]),
                    "topout": int(r["topout"]),
                    "det": {
                        175: int(r["det175"]),
                        172: int(r["det172"]),
                        165: int(r["det165"]),
                        161: int(r["det161"]),
                        156: int(r["det156"]),
                    },
                    "trace": [],
                }
    for p in trace_paths:
        with open_maybe_gz(p) as f:
            for r in csv.DictReader(f):
                s = int(r["seed"])
                if s in games:
                    wc_s = r["world_cost_milli"]
                    wc = float("nan") if wc_s == "nan" else float(wc_s) / 1000.0
                    games[s]["trace"].append((int(r["lock"]), int(r["dug"]), wc))
    return games


def make_predictors(cal):
    bp = cal["beta_pace"]
    bc = cal["beta_cost"]
    beg = cal["beta_eg"]

    def pred_p(d):
        return (bp[0] + bp[1] * (100 - d)) if d <= 85 else (beg[0] + beg[1] * (100 - d))

    def pred_c(d, wc):
        if d <= 85 and not math.isnan(wc):
            return bc[0] + bc[1] * (100 - d) + bc[2] * wc
        return pred_p(d)

    return pred_p, pred_c


def run_stopping_on_game(g, kind, thresholds, pred_p, pred_c, det_target=None):
    """Returns (tau, survived_to_finish: bool)."""
    N = g["locks"]
    if kind == "full":
        return N, True
    if kind == "det":
        ds = g["det"].get(det_target, 0)
        return (ds, False) if ds > 0 else (N, True)
    if kind == "dp_pace":
        last_d = -1
        for lock, d, wc in g["trace"]:
            if d < 100 and d != last_d:
                last_d = d
                if (lock + pred_p(d)) > thresholds[d]:
                    return lock, False
        return N, True
    if kind == "dp_pace_d1":
        last_d = -1
        for lock, d, wc in g["trace"]:
            if 1 <= d < 100 and d != last_d:
                last_d = d
                if (lock + pred_p(d)) > thresholds[d]:
                    return lock, False
        return N, True
    if kind == "dp_cost":
        last_d = -1
        for lock, d, wc in g["trace"]:
            if d < 100 and d != last_d:
                last_d = d
                if (lock + pred_c(d, wc)) > thresholds[d]:
                    return lock, False
        return N, True
    if kind == "dp_cost_d1":
        last_d = -1
        for lock, d, wc in g["trace"]:
            if 1 <= d < 100 and d != last_d:
                last_d = d
                if (lock + pred_c(d, wc)) > thresholds[d]:
                    return lock, False
        return N, True
    if kind == "dp_cost_lock":
        for lock, d, wc in g["trace"]:
            if d < 100 and (lock + pred_c(d, wc)) > thresholds[d]:
                return lock, False
        return N, True
    raise ValueError(kind)


def bootstrap_ci(samples_fn, n_boot=10000, seed=20261228):
    rng = random.Random(seed)
    vals = [samples_fn(rng) for _ in range(n_boot)]
    vals.sort()
    lo = vals[int(0.025 * n_boot)]
    hi = vals[int(0.975 * n_boot)]
    return lo, hi


def main():
    dp_data = json.load(open("research/optimal_stopping/frozen_dp_64.json"))
    cal = dp_data["calibration"]
    pred_p, pred_c = make_predictors(cal)

    godruns = load_data_gz(
        ["research/optimal_stopping/data/godruns_le170_sum.csv"],
        ["research/optimal_stopping/data/godruns_le170_trace.csv.gz"],
    )
    blind = load_data_gz(
        [
            "research/optimal_stopping/data/blind_b1_sum.csv",
            "research/optimal_stopping/data/blind_b2_sum.csv",
        ],
        [
            "research/optimal_stopping/data/blind_b1_trace.csv.gz",
            "research/optimal_stopping/data/blind_b2_trace.csv.gz",
        ],
    )
    god_list = [g for g in godruns.values() if g["topout"] == 0]
    blind_list = [g for g in blind.values() if g["topout"] == 0]
    blind_locks = [g["locks"] for g in blind_list]
    mean_N = sum(blind_locks) / len(blind_locks)
    sd_N = math.sqrt(sum((x - mean_N) ** 2 for x in blind_locks) / (len(blind_locks) - 1))

    print(f"=== PART A: Out-of-sample Real <=170 God-Runs (N={len(god_list)}, topouts={len(godruns)-len(god_list)}) ===")
    print(f"  Locks distribution: min={min(g['locks'] for g in god_list)}, max={max(g['locks'] for g in god_list)}, <=168: {sum(1 for g in god_list if g['locks']<=168)}, <=165: {sum(1 for g in god_list if g['locks']<=165)}")
    print(f"=== PART B: Fresh OS-Random Blind Set (N={len(blind_list)}, topouts={len(blind)-len(blind_list)}) ===")
    print(f"  mean N = {mean_N:.3f}, sd N = {sd_N:.3f}, min = {min(blind_locks)}, max = {max(blind_locks)}")
    print(f"  hits <=175: {sum(1 for x in blind_locks if x<=175)}/{len(blind_locks)}, <=172: {sum(1 for x in blind_locks if x<=172)}/{len(blind_locks)}")

    print("\n=== 1. EMPIRICAL vs DP-PREDICTED E[tau] ON N=64 FRESH BLIND GAMES (c0=8) ===")
    print(f"{'Target':>6} | {'Full':>6} | {'DetBnd':>6} | {'DP-P(pred)':>10} | {'DP-P(d>=1)':>10} | {'DP-C(pred)':>10} | {'DP-C(emp)':>9} | {'DP-C(d>=1)':>10} | {'DP-CLock':>8}")
    for T in [175, 172, 170, 165, 161, 156]:
        dp_p = dp_data["dp"][str(T)]["8"]["pace"]
        dp_c = dp_data["dp"][str(T)]["8"]["cost"]
        det_str = "-"
        if T in (175, 172, 165, 161, 156):
            det_taus = [run_stopping_on_game(g, "det", None, pred_p, pred_c, T)[0] for g in blind_list]
            det_str = f"{sum(det_taus)/len(det_taus):6.2f}"
        p_taus = [run_stopping_on_game(g, "dp_pace_d1", dp_p["thresholds"], pred_p, pred_c)[0] for g in blind_list]
        c_taus = [run_stopping_on_game(g, "dp_cost", dp_c["thresholds"], pred_p, pred_c)[0] for g in blind_list]
        cd1_taus = [run_stopping_on_game(g, "dp_cost_d1", dp_c["thresholds"], pred_p, pred_c)[0] for g in blind_list]
        cl_taus = [run_stopping_on_game(g, "dp_cost_lock", dp_c["thresholds"], pred_p, pred_c)[0] for g in blind_list]
        print(
            f"{T:6d} | {mean_N:6.2f} | {det_str:>6} | {dp_p['e_tau_dp']:10.2f} | {sum(p_taus)/len(p_taus):10.2f} | "
            f"{dp_c['e_tau_dp']:10.2f} | {sum(c_taus)/len(c_taus):9.2f} | {sum(cd1_taus)/len(cd1_taus):10.2f} | {sum(cl_taus)/len(cl_taus):8.2f}"
        )

    print("\n=== 2. ASSUMPTION-FREE REAL-100L THROUGHPUT AT T=170 (Part A N=32 retention x Part B N=64 E[tau]) ===")
    for c0 in [4, 8, 12, 16, 20]:
        dp_p = dp_data["dp"]["170"][str(c0)]["pace"]
        dp_c = dp_data["dp"]["170"][str(c0)]["cost"]
        ret_p = [1 if run_stopping_on_game(g, "dp_pace_d1", dp_p["thresholds"], pred_p, pred_c)[1] else 0 for g in god_list]
        ret_c = [1 if run_stopping_on_game(g, "dp_cost", dp_c["thresholds"], pred_p, pred_c)[1] else 0 for g in god_list]
        ret_cd1 = [1 if run_stopping_on_game(g, "dp_cost_d1", dp_c["thresholds"], pred_p, pred_c)[1] else 0 for g in god_list]
        ret_cl = [1 if run_stopping_on_game(g, "dp_cost_lock", dp_c["thresholds"], pred_p, pred_c)[1] else 0 for g in god_list]

        tau_p = [run_stopping_on_game(g, "dp_pace_d1", dp_p["thresholds"], pred_p, pred_c)[0] for g in blind_list]
        tau_c = [run_stopping_on_game(g, "dp_cost", dp_c["thresholds"], pred_p, pred_c)[0] for g in blind_list]
        tau_cd1 = [run_stopping_on_game(g, "dp_cost_d1", dp_c["thresholds"], pred_p, pred_c)[0] for g in blind_list]
        tau_cl = [run_stopping_on_game(g, "dp_cost_lock", dp_c["thresholds"], pred_p, pred_c)[0] for g in blind_list]

        def calc_mult(rets, taus, ns):
            return (sum(rets) / len(rets)) * (c0 + sum(ns) / len(ns)) / (c0 + sum(taus) / len(taus))

        mp = calc_mult(ret_p, tau_p, blind_locks)
        mc = calc_mult(ret_c, tau_c, blind_locks)
        mcd1 = calc_mult(ret_cd1, tau_cd1, blind_locks)
        mcl = calc_mult(ret_cl, tau_cl, blind_locks)

        ng, nb = len(god_list), len(blind_list)
        lo_p, hi_p = bootstrap_ci(
            lambda rng: calc_mult(
                [ret_p[rng.randrange(ng)] for _ in range(ng)],
                [tau_p[rng.randrange(nb)] for _ in range(nb)],
                blind_locks,
            )
        )
        lo_c, hi_c = bootstrap_ci(
            lambda rng: calc_mult(
                [ret_c[rng.randrange(ng)] for _ in range(ng)],
                [tau_c[rng.randrange(nb)] for _ in range(nb)],
                blind_locks,
            )
        )
        lo_cd1, hi_cd1 = bootstrap_ci(
            lambda rng: calc_mult(
                [ret_cd1[rng.randrange(ng)] for _ in range(ng)],
                [tau_cd1[rng.randrange(nb)] for _ in range(nb)],
                blind_locks,
            )
        )
        lo_ratio, hi_ratio = bootstrap_ci(
            lambda rng: (
                (lambda ig, ib: calc_mult([ret_c[i] for i in ig], [tau_c[j] for j in ib], [blind_locks[j] for j in ib])
                 / max(1e-9, calc_mult([ret_p[i] for i in ig], [tau_p[j] for j in ib], [blind_locks[j] for j in ib])))
                ([rng.randrange(ng) for _ in range(ng)], [rng.randrange(nb) for _ in range(nb)])
            )
        )
        print(
            f"  c0={c0:2d}: DP-Pace(d>=1)={mp:.2f}x [{lo_p:.2f}, {hi_p:.2f}] (ret={sum(ret_p):2d}/32={100*sum(ret_p)/ng:.1f}%, tau={sum(tau_p)/nb:.1f}, DP={dp_p['mult_dp']:.2f}x)"
        )
        print(
            f"         DP-Cost(d>=0)={mc:.2f}x [{lo_c:.2f}, {hi_c:.2f}] (ret={sum(ret_c):2d}/32={100*sum(ret_c)/ng:.1f}%, tau={sum(tau_c)/nb:.1f}, DP={dp_c['mult_dp']:.2f}x) | C/P={mc/max(1e-9,mp):.3f}x [{lo_ratio:.3f}, {hi_ratio:.3f}]"
        )
        print(
            f"         DP-Cost(d>=1)={mcd1:.2f}x [{lo_cd1:.2f}, {hi_cd1:.2f}] (ret={sum(ret_cd1):2d}/32={100*sum(ret_cd1)/ng:.1f}%, tau={sum(tau_cd1)/nb:.1f})"
        )
        print(
            f"         DP-Cost(lock)={mcl:.2f}x (ret={sum(ret_cl):2d}/32={100*sum(ret_cl)/ng:.1f}%, tau={sum(tau_cl)/nb:.1f})"
        )

    print("\n=== 3. DEEPER TAIL RETENTION CHECK (<=168 N=7, <=165 N=1) AT c0=8 ===")
    for sub_t, dp_t in [(168, 170), (165, 165)]:
        sub = [g for g in god_list if g["locks"] <= sub_t]
        dp_p = dp_data["dp"][str(dp_t)]["8"]["pace"]
        dp_c = dp_data["dp"][str(dp_t)]["8"]["cost"]
        rp = sum(1 for g in sub if run_stopping_on_game(g, "dp_pace_d1", dp_p["thresholds"], pred_p, pred_c)[1])
        rc = sum(1 for g in sub if run_stopping_on_game(g, "dp_cost", dp_c["thresholds"], pred_p, pred_c)[1])
        rc1 = sum(1 for g in sub if run_stopping_on_game(g, "dp_cost_d1", dp_c["thresholds"], pred_p, pred_c)[1])
        print(f"  Games <= {sub_t} (N={len(sub)}) under T={dp_t} policy: DP-Pace(d>=1) {rp}/{len(sub)}, DP-Cost(d>=0) {rc}/{len(sub)}, DP-Cost(d>=1) {rc1}/{len(sub)}")

    print("\n=== 4. DIRECT PAIRED CHECK ON N=64 FRESH BLIND GAMES AT T=175 (c0=8) ===")
    dp_p175 = dp_data["dp"]["175"]["8"]["pace"]
    dp_c175 = dp_data["dp"]["175"]["8"]["cost"]
    for name, kind, th, dt in [
        ("Full", "full", None, None),
        ("Det-175", "det", None, 175),
        ("DP-P(d1)", "dp_pace_d1", dp_p175["thresholds"], None),
        ("DP-C(d0)", "dp_cost", dp_c175["thresholds"], None),
        ("DP-C(d1)", "dp_cost_d1", dp_c175["thresholds"], None),
    ]:
        outs = [run_stopping_on_game(g, kind, th, pred_p, pred_c, dt) for g in blind_list]
        hits = sum(1 for g, (tau, surv) in zip(blind_list, outs) if surv and g["locks"] <= 175)
        mt = sum(tau for tau, _ in outs) / len(outs)
        tput = (hits / len(outs)) / (8.0 + mt)
        print(f"  {name:8s}: hits={hits:2d}/{len(outs)}, E[tau]={mt:6.2f}, tput={tput:.6f}")


if __name__ == "__main__":
    main()
