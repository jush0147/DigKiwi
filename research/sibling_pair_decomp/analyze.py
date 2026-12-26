#!/usr/bin/env python3
"""Exact pairwise & individual Bayes-bias decomposition on depth-10 competing sibling pairs
(s_A, s_B) of wide_v2_48_net (pure Python stdlib, zero external deps)."""
import json
import math
import random
import sys
from pathlib import Path


def mean(xs):
    return sum(xs) / len(xs)


def sample_var(xs):
    m = mean(xs)
    return sum((x - m) ** 2 for x in xs) / (len(xs) - 1)


def solve_linear(A, b):
    n = len(b)
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(M[r][col]))
        M[col], M[piv] = M[piv], M[col]
        diag = M[col][col]
        if abs(diag) < 1e-12:
            continue
        inv = 1.0 / diag
        for j in range(col, n + 1):
            M[col][j] *= inv
        for r in range(n):
            if r != col and M[r][col] != 0.0:
                f = M[r][col]
                for j in range(col, n + 1):
                    M[r][j] -= f * M[col][j]
    return [M[i][n] for i in range(n)]


def bootstrap_ci(n, stat_fn, n_boot=10000, seed=20261226):
    rng = random.Random(seed)
    stats = []
    for _ in range(n_boot):
        idx = [rng.randrange(n) for _ in range(n)]
        stats.append(stat_fn(idx))
    stats.sort()
    return stats[int(0.025 * n_boot)], stats[int(0.975 * n_boot)]


def dv_pred(r, stage):
    """Predicted advantage of s_A over s_B (in rows, higher means s_A better)."""
    return (r["d_a"] - r["d_b"]) - (r[f"c_{stage}_a"] - r[f"c_{stage}_b"])


def analyze_subset(recs, T, label):
    N = len(recs)
    if N < 10:
        print(f"\n[{label}] N={N} (too small, skipping)")
        return
    K = len(recs[0][f"y{T}_a"])

    # Per-pair CRN differences Delta Y_k = Y_A,k - Y_B,k
    ya_bar = [mean(r[f"y{T}_a"]) for r in recs]
    yb_bar = [mean(r[f"y{T}_b"]) for r in recs]
    sa2 = [sample_var(r[f"y{T}_a"]) for r in recs]
    sb2 = [sample_var(r[f"y{T}_b"]) for r in recs]

    dy_bar = []
    sdy2 = []
    for r in recs:
        diffs = [a - b for a, b in zip(r[f"y{T}_a"], r[f"y{T}_b"])]
        dy_bar.append(mean(diffs))
        sdy2.append(sample_var(diffs))

    irred_dy = mean(sdy2)
    irred_ind = 0.5 * (mean(sa2) + mean(sb2))
    rho_fut = 1.0 - irred_dy / (2.0 * irred_ind)
    mean_dy = mean(dy_bar)
    sig_dy_var = sample_var(dy_bar) - irred_dy / K
    sig_dy_ms = mean([x * x - s / K for x, s in zip(dy_bar, sdy2)])

    ci_mdy = bootstrap_ci(N, lambda idx: mean([dy_bar[i] for i in idx]))
    ci_sig = bootstrap_ci(
        N,
        lambda idx: sample_var([dy_bar[i] for i in idx]) - mean([sdy2[i] for i in idx]) / K,
    )

    # Game-grouped 5-fold CV for individual intercept mu0
    seeds = sorted(set(r["seed"] for r in recs))
    s2f = {s: i % 5 for i, s in enumerate(seeds)}
    folds = [s2f[r["seed"]] for r in recs]

    print(f"\n================ {label} | T={T} LOCKS (N={N}, K={K}, games={len(seeds)}) ================")
    print(f"  True mean advantage of net-winner (s_A - s_B) : {mean_dy:+.4f}  95% CI [{ci_mdy[0]:+.4f}, {ci_mdy[1]:+.4f}] rows")
    print(f"  CRN future noise s_dy^2 (vs 2*s_ind^2)        : {irred_dy:.4f} vs {2*irred_ind:.4f} (future CRN corr={rho_fut:+.3f})")
    print(f"  Pairwise signal Var(Delta V*) / E[Delta V*^2] : {sig_dy_var:.4f} [{ci_sig[0]:.4f}, {ci_sig[1]:.4f}] / {sig_dy_ms:.4f}")

    for name, stage in [("flux", "flux"), ("flux+leaf", "leaf"), ("flux+leaf+net", "net")]:
        dvs = [dv_pred(r, stage) for r in recs]
        # Pairwise unbiased Bias^2 (ZERO free parameters!)
        u_pair = [(dy_bar[i] - dvs[i]) ** 2 - sdy2[i] / K for i in range(N)]
        b2_pair = mean(u_pair)
        ci_bp = bootstrap_ci(N, lambda idx: mean([u_pair[i] for i in idx]))

        # Individual depth-10 unbiased Bias^2 (OOF intercept mu0 on D_T - (d - c_m) = Y - d + c_m)
        u_ind = []
        for f in range(5):
            tr = [i for i in range(N) if folds[i] != f]
            te = [i for i in range(N) if folds[i] == f]
            mu0 = mean(
                [ya_bar[i] - recs[i]["d_a"] + recs[i][f"c_{stage}_a"] for i in tr]
                + [yb_bar[i] - recs[i]["d_b"] + recs[i][f"c_{stage}_b"] for i in tr]
            )
            for i in te:
                ea = ya_bar[i] - (mu0 + recs[i]["d_a"] - recs[i][f"c_{stage}_a"])
                eb = yb_bar[i] - (mu0 + recs[i]["d_b"] - recs[i][f"c_{stage}_b"])
                u_ind.append(0.5 * ((ea * ea - sa2[i] / K) + (eb * eb - sb2[i] / K)))
        b2_ind = mean(u_ind)
        ci_bi = bootstrap_ci(N, lambda idx: mean([u_ind[i] for i in idx]))

        rho_err = 1.0 - b2_pair / (2.0 * b2_ind) if b2_ind > 1e-6 else 0.0
        ci_rho = bootstrap_ci(
            N,
            lambda idx: 1.0
            - mean([u_pair[i] for i in idx]) / max(1e-6, 2.0 * mean([u_ind[i] for i in idx])),
        )
        r2_pair = 1.0 - b2_pair / sig_dy_var if sig_dy_var > 1e-6 else 0.0
        skill_ms = 1.0 - b2_pair / sig_dy_ms if sig_dy_ms > 1e-6 else 0.0

        # Head-to-head decision value: if evaluator picks s_A when dv>=0 else s_B,
        # what is E[Y_chosen - Y_unchosen]?
        chosen_adv = [dy_bar[i] if dvs[i] >= 0.0 else -dy_bar[i] for i in range(N)]
        adv_m = mean(chosen_adv)
        ci_adv = bootstrap_ci(N, lambda idx: mean([chosen_adv[i] for i in idx]))
        agree_net = 100.0 * sum(1 for v in dvs if v >= 0.0) / N

        print(
            f"  {name:14s}: PairBias^2={b2_pair:+.4f} [{ci_bp[0]:+.4f},{ci_bp[1]:+.4f}] (RMSE={math.sqrt(max(0,b2_pair)):.3f}) | "
            f"IndBias^2={b2_ind:+.4f} [{ci_bi[0]:+.4f},{ci_bi[1]:+.4f}] | "
            f"rho_err={rho_err:+.3f} [{ci_rho[0]:+.3f},{ci_rho[1]:+.3f}] | "
            f"R2_pair={r2_pair:.3f} skill={skill_ms:.3f} | "
            f"adv={adv_m:+.4f} [{ci_adv[0]:+.4f},{ci_adv[1]:+.4f}] (agree={agree_net:4.1f}%)"
        )

    # Check net vs leaf direct decision advantage on disagreements
    dis = [i for i in range(N) if dv_pred(recs[i], "leaf") < 0.0]
    if len(dis) >= 5:
        dis_adv = [dy_bar[i] for i in dis]
        ci_da = bootstrap_ci(len(dis), lambda idx: mean([dis_adv[i] for i in idx]))
        print(
            f"  net vs leaf disagreements (n={len(dis)}/{N}, {100*len(dis)/N:.1f}%): "
            f"net wins by {mean(dis_adv):+.4f} [{ci_da[0]:+.4f}, {ci_da[1]:+.4f}] rows/flip"
        )

    # Check 3-weight OOF pairwise calibration: dy ~ w_d*(dA-dB) - w_f*df - w_l*dl - w_n*dn
    if label == "ALL PAIRS":
        X = [
            [
                float(r["d_a"] - r["d_b"]),
                -(r["c_flux_a"] - r["c_flux_b"]),
                -((r["c_leaf_a"] - r["c_flux_a"]) - (r["c_leaf_b"] - r["c_flux_b"])),
                -((r["c_net_a"] - r["c_leaf_a"]) - (r["c_net_b"] - r["c_leaf_b"])),
            ]
            for r in recs
        ]
        oof = [0.0] * N
        ws = []
        for f in range(5):
            tr = [i for i in range(N) if folds[i] != f]
            te = [i for i in range(N) if folds[i] == f]
            A = [[sum(X[i][j] * X[i][k] for i in tr) for k in range(4)] for j in range(4)]
            b = [sum(X[i][j] * dy_bar[i] for i in tr) for j in range(4)]
            w = solve_linear(A, b)
            ws.append(w)
            for i in te:
                oof[i] = sum(w[j] * X[i][j] for j in range(4))
        b2_4w = mean([(dy_bar[i] - oof[i]) ** 2 - sdy2[i] / K for i in range(N)])
        dvs_net = [dv_pred(r, "net") for r in recs]
        b2_net = mean([(dy_bar[i] - dvs_net[i]) ** 2 - sdy2[i] / K for i in range(N)])
        diff = [(dy_bar[i] - dvs_net[i]) ** 2 - (dy_bar[i] - oof[i]) ** 2 for i in range(N)]
        ci_d = bootstrap_ci(N, lambda idx: mean([diff[i] for i in idx]))
        mw = [mean([w[j] for w in ws]) for j in range(4)]
        print(
            f"  4-weight OOF pair fit: w=[d={mw[0]:.3f}, flux={mw[1]:.3f}, leaf_d={mw[2]:.3f}, net_d={mw[3]:.3f}] "
            f"PairBias^2 {b2_net:.4f} -> {b2_4w:.4f} (red={b2_net-b2_4w:+.4f} [{ci_d[0]:+.4f}, {ci_d[1]:+.4f}])"
        )


def main():
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("research/sibling_pair_decomp/results/pairs_40.jsonl")
    recs = [json.loads(l) for l in path.open() if l.strip()]
    K = len(recs[0]["y24_a"])
    da = sum(r["dead_a"] for r in recs)
    db = sum(r["dead_b"] for r in recs)
    print(f"Loaded {len(recs)} depth-10 competing sibling pairs from {path}")
    print(f"Overflow/dead rollouts: A={da}/{len(recs)*K} ({100*da/(len(recs)*K):.3f}%), B={db}/{len(recs)*K} ({100*db/(len(recs)*K):.3f}%)")

    same_dig = [r for r in recs if r["d_a"] == r["d_b"]]
    cross_dig = [r for r in recs if r["d_a"] != r["d_b"]]
    close_pairs = [r for r in recs if dv_pred(r, "net") < 0.25]
    wide_pairs = [r for r in recs if dv_pred(r, "net") >= 0.25]

    for T in [24, 16]:
        analyze_subset(recs, T, "ALL PAIRS")
        if T == 24:
            analyze_subset(same_dig, T, "SAME-DIG (d_A == d_B)")
            analyze_subset(cross_dig, T, "CROSS-DIG (d_A != d_B)")
            analyze_subset(close_pairs, T, "RAZOR-CLOSE (dv_net < 0.25)")
            analyze_subset(wide_pairs, T, "CLEAR-LEAD (dv_net >= 0.25)")


if __name__ == "__main__":
    main()
