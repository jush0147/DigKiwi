#!/usr/bin/env python3
"""Unbiased split-half de-noised analysis of board tail-value heterogeneity and net.bin error."""
import collections
import csv
import math
import random
import sys


def lse(vals, theta):
    if theta == 0.0:
        return sum(vals) / len(vals)
    m = max(vals)
    return m + math.log(sum(math.exp(theta * (v - m)) for v in vals) / len(vals)) / theta


def sample_var(vals):
    mu = sum(vals) / len(vals)
    return sum((x - mu) ** 2 for x in vals) / (len(vals) - 1)


def cov(xs, ys):
    n = len(xs)
    mx = sum(xs) / n
    my = sum(ys) / n
    return sum((xs[i] - mx) * (ys[i] - my) for i in range(n)) / (n - 1)


def corr(xs, ys):
    vx = cov(xs, xs)
    vy = cov(ys, ys)
    if vx <= 0 or vy <= 0:
        return float("nan")
    return cov(xs, ys) / math.sqrt(vx * vy)


def main():
    paths = sys.argv[1:]
    boards = collections.defaultdict(lambda: {"meta": None, "futs": {}})
    for p in paths:
        with open(p, newline="") as f:
            for r in csv.DictReader(f):
                b = int(r["seed"])
                if boards[b]["meta"] is None:
                    boards[b]["meta"] = {
                        "static_cost": float(r["static_cost"]),
                        "cap_cells": int(r["cap_cells"]),
                        "cap_h": int(r["cap_h"]),
                        "cover_top": int(r["cover_top"]),
                        "g": int(r["g"]),
                        "hold": r["hold"],
                        "cur": r["cur"],
                        "adj_near": int(r["adj_near"]),
                        "adj_deep": int(r["adj_deep"]),
                    }
                boards[b]["futs"][int(r["future_idx"])] = float(r["progress"])

    keys = sorted(b for b in boards if len(boards[b]["futs"]) == 64)
    n = len(keys)
    print(f"Loaded N={n} complete boards (each M=64 independent 10-lock futures = {n*64} rollouts)\n")

    # Build split-half A (0..32) and B (32..64) statistics per board
    mA, mB = [], []
    vA, vB = [], []
    tA = {0.80: [], 1.35: [], 1.67: []}
    tB = {0.80: [], 1.35: [], 1.67: []}
    dA = {0.80: [], 1.35: [], 1.67: []}
    dB = {0.80: [], 1.35: [], 1.67: []}
    sc = []  # -static_cost (higher is better, same sign as progress)
    metas = []

    dead_cnt = 0
    for b in keys:
        fs = [boards[b]["futs"][i] for i in range(64)]
        dead_cnt += sum(1 for x in fs if x <= -19.5)
        a, bb = fs[:32], fs[32:]
        ma, mb = lse(a, 0.0), lse(bb, 0.0)
        mA.append(ma)
        mB.append(mb)
        vA.append(sample_var(a))
        vB.append(sample_var(bb))
        for th in [0.80, 1.35, 1.67]:
            ta, tb = lse(a, th), lse(bb, th)
            tA[th].append(ta)
            tB[th].append(tb)
            dA[th].append(ta - ma)
            dB[th].append(tb - mb)
        sc.append(-boards[b]["meta"]["static_cost"])
        metas.append(boards[b]["meta"])

    print(f"Top-out / dead rollouts: {dead_cnt}/{n*64} ({100*dead_cnt/(n*64):.3f}%)")
    print(f"Mean 10-lock progress: {sum(mA+mB)/(2*n):.3f} rows, Mean within-board SD(G|s): {math.sqrt(sum(vA+vB)/(2*n)):.3f} rows\n")

    rng = random.Random(20261229)

    def boot_stat(fn, n_boot=10000):
        pt = fn(list(range(n)))
        bs = sorted(fn([rng.randrange(n) for _ in range(n)]) for _ in range(n_boot))
        return pt, bs[int(0.025 * n_boot)], bs[int(0.975 * n_boot)]

    def sd_true(xs, ys):
        return lambda idx: math.sqrt(max(0.0, cov([xs[i] for i in idx], [ys[i] for i in idx])))

    def var_true(xs, ys):
        return lambda idx: cov([xs[i] for i in idx], [ys[i] for i in idx])

    def corr_true(xA, xB, yA, yB):
        def _f(idx):
            xa = [xA[i] for i in idx]
            xb = [xB[i] for i in idx]
            ya = [yA[i] for i in idx]
            yb = [yB[i] for i in idx]
            vx = cov(xa, xb)
            vy = cov(ya, yb)
            if vx <= 1e-9 or vy <= 1e-9:
                return float("nan")
            cxy = 0.5 * (cov(xa, yb) + cov(xb, ya))
            return max(-1.0, min(1.0, cxy / math.sqrt(vx * vy)))
        return _f

    print("=== 1. Unbiased Split-Half Signal Decomposition Across Real Steady-State Boards ===")
    pt, lo, hi = boot_stat(sd_true(mA, mB))
    print(f"  SD_true(V_mean(s))               : {pt:.4f} rows  [{lo:.4f}, {hi:.4f}]")
    pt_v, lo_v, hi_v = boot_stat(sd_true(vA, vB))
    print(f"  SD_true(Var(G|s))                : {pt_v:.4f} rows² [{lo_v:.4f}, {hi_v:.4f}]")
    for th in [0.80, 1.35, 1.67]:
        pt_t, lo_t, hi_t = boot_stat(sd_true(tA[th], tB[th]))
        pt_d, lo_d, hi_d = boot_stat(sd_true(dA[th], dB[th]))
        pt_vd, lo_vd, hi_vd = boot_stat(var_true(dA[th], dB[th]))
        pt_r, lo_r, hi_r = boot_stat(corr_true(mA, mB, tA[th], tB[th]))
        mean_prem = sum(dA[th] + dB[th]) / (2 * n)
        print(f"\n  --- Tilt θ = {th:.2f} (mean tail premium = {mean_prem:+.4f} rows) ---")
        print(f"    SD_true(V_tail(s))             : {pt_t:.4f} rows  [{lo_t:.4f}, {hi_t:.4f}]")
        print(f"    Var_true(Δ_tail(s))            : {pt_vd:+.5f} rows² [{lo_vd:+.5f}, {hi_vd:+.5f}]")
        print(f"    SD_true(Δ_tail(s))             : {pt_d:.4f} rows  [{lo_d:.4f}, {hi_d:.4f}]")
        print(f"    ρ_true(V_mean, V_tail)         : {pt_r:.4f}       [{lo_r:.4f}, {hi_r:.4f}]")

    print("\n=== 2. De-Noised net.bin (predict+cap+leaf+net) Accuracy & Reducible Bayes Error ===")
    for label, yA, yB in [
        ("V_mean(s) (θ=0.00)", mA, mB),
        ("V_tail(s) (θ=1.35)", tA[1.35], tB[1.35]),
        ("V_tail(s) (θ=1.67)", tA[1.67], tB[1.67]),
    ]:
        def r2_fn(idx):
            s = [sc[i] for i in idx]
            ya = [yA[i] for i in idx]
            yb = [yB[i] for i in idx]
            vy = cov(ya, yb)
            vs = cov(s, s)
            if vy <= 1e-9 or vs <= 1e-9:
                return float("nan")
            csy = 0.5 * (cov(s, ya) + cov(s, yb))
            return min(1.0, (csy * csy) / (vs * vy))

        def red_mse_fn(idx):
            s = [sc[i] for i in idx]
            ya = [yA[i] for i in idx]
            yb = [yB[i] for i in idx]
            vy = cov(ya, yb)
            vs = cov(s, s)
            csy = 0.5 * (cov(s, ya) + cov(s, yb))
            return max(0.0, vy - (csy * csy) / vs)

        r2, r2_lo, r2_hi = boot_stat(r2_fn)
        mse, mse_lo, mse_hi = boot_stat(red_mse_fn)
        print(
            f"  {label:20s}: R²_true = {r2:.4f} [{r2_lo:.4f}, {r2_hi:.4f}]  "
            f"Reducible Bayes MSE = {mse:.4f} rows² [{mse_lo:.4f}, {mse_hi:.4f}] (RMSE={math.sqrt(mse):.3f} rows)"
        )

    print("\n=== 3. Feature Correlations with net.bin Residual & Pure Tail Premium Δ_tail(1.67) ===")
    # Linear fit of V_mean on -static_cost
    y_full = [0.5 * (mA[i] + mB[i]) for i in range(n)]
    d_full = [0.5 * (dA[1.67][i] + dB[1.67][i]) for i in range(n)]
    v_full = [0.5 * (vA[i] + vB[i]) for i in range(n)]
    slope = cov(sc, y_full) / cov(sc, sc)
    inter = sum(y_full) / n - slope * sum(sc) / n
    resid = [y_full[i] - (inter + slope * sc[i]) for i in range(n)]

    feats = {
        "static_cost": [m["static_cost"] for m in metas],
        "cap_cells": [m["cap_cells"] for m in metas],
        "cap_h": [m["cap_h"] for m in metas],
        "cover_top": [m["cover_top"] for m in metas],
        "g_visible": [m["g"] for m in metas],
        "adj_near(0..3)": [m["adj_near"] for m in metas],
        "adj_deep(4..g)": [m["adj_deep"] for m in metas],
        "hold_is_I": [1.0 if m["hold"] == "I" else 0.0 for m in metas],
        "hold_is_O": [1.0 if m["hold"] == "O" else 0.0 for m in metas],
        "hold_is_T": [1.0 if m["hold"] == "T" else 0.0 for m in metas],
    }
    print(f"  {'Feature':16s} {'r(V_mean)':>10s} {'r(net_resid)':>13s} {'r(Δ_tail167)':>13s} {'r(Var(G|s))':>12s}")
    for fname, fvals in feats.items():
        print(
            f"  {fname:16s} {corr(fvals, y_full):+10.3f} {corr(fvals, resid):+13.3f} "
            f"{corr(fvals, d_full):+13.3f} {corr(fvals, v_full):+12.3f}"
        )


if __name__ == "__main__":
    main()
