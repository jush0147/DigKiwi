#!/usr/bin/env python3
"""Exact 3-way orthogonal Bayes-bias vs irreducible-variance vs hole-5..9 decomposition
and structural residual audit for wide_v2_48_net (pure Python stdlib, zero external deps)."""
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
    """Gaussian elimination with partial pivoting for small dense systems."""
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


def extract_features(rec):
    cap = rec["cap"]
    hand = rec["hand"]
    bag = rec["bag"]
    holes = rec["holes"]
    rows = [(cap >> (10 * r)) & 0x3FF for r in range(6)]
    cells = bin(cap).count("1")
    top3_cells = bin(cap >> 30).count("1")

    col_h = [0] * 10
    col_cnt = [0] * 10
    enclosed_gaps = 0
    col_trans = 0
    for c in range(10):
        prev = 1  # garbage below row 0
        h = 0
        cnt = 0
        for r in range(6):
            bit = (rows[r] >> c) & 1
            if bit:
                h = r + 1
                cnt += 1
            if bit != prev:
                col_trans += 1
            prev = bit
        if prev == 1:
            col_trans += 1
        col_h[c] = h
        col_cnt[c] = cnt
        enclosed_gaps += h - cnt

    max_h = max(col_h)
    mean_h = sum(col_h) / 10.0
    bumpiness = sum(abs(col_h[c] - col_h[c + 1]) for c in range(9))

    row_trans = 0
    for r in range(6):
        prev = 1
        for c in range(10):
            bit = (rows[r] >> c) & 1
            if bit != prev:
                row_trans += 1
            prev = bit
        if prev == 0:
            row_trans += 1

    cov = [col_cnt[holes[i]] for i in range(5)]
    h0_edge = 1.0 if holes[0] in (0, 9) else 0.0
    h01_dist = abs(holes[0] - holes[1])
    h12_dist = abs(holes[1] - holes[2])
    h23_dist = abs(holes[2] - holes[3])
    h34_dist = abs(holes[3] - holes[4])

    hand_I = 1.0 if hand == 0 else 0.0
    hand_O = 1.0 if hand == 1 else 0.0
    hand_SZ = 1.0 if hand in (3, 4) else 0.0
    bag_has_I = 1.0 if (bag & 1) else 0.0
    bag_size = float(bin(bag & 127).count("1"))

    leaf_delta = rec["c_leaf"] - rec["c_flux"]
    net_delta = rec["c_net"] - rec["c_leaf"]

    feats_s4 = [
        ("cells", float(cells)),
        ("top3_cells", float(top3_cells)),
        ("max_h", float(max_h)),
        ("mean_h", mean_h),
        ("bumpiness", float(bumpiness)),
        ("enclosed_gaps", float(enclosed_gaps)),
        ("row_trans", float(row_trans)),
        ("col_trans", float(col_trans)),
        ("cov_0", float(cov[0])),
        ("cov_1", float(cov[1])),
        ("cov_2", float(cov[2])),
        ("cov_3", float(cov[3])),
        ("sum_cov_03", float(sum(cov[:4]))),
        ("h0_edge", h0_edge),
        ("h01_dist", float(h01_dist)),
        ("h12_dist", float(h12_dist)),
        ("h23_dist", float(h23_dist)),
        ("hand_I", hand_I),
        ("hand_O", hand_O),
        ("hand_SZ", hand_SZ),
        ("bag_has_I", bag_has_I),
        ("bag_size", bag_size),
        ("leaf_delta", leaf_delta),
        ("net_delta", net_delta),
    ]
    feats_h5 = [
        ("cov_4_oracle", float(cov[4])),
        ("h34_dist_oracle", float(h34_dist)),
    ]
    return feats_s4, feats_h5


def oof_calibrate(costs, y_bars, folds, affine=False):
    """5-fold out-of-fold calibration of V_hat = a - b * cost (b=1 if not affine)."""
    n = len(costs)
    preds = [0.0] * n
    slopes = []
    for f in range(5):
        tr = [i for i in range(n) if folds[i] != f]
        te = [i for i in range(n) if folds[i] == f]
        if not affine:
            mu0 = mean([y_bars[i] + costs[i] for i in tr])
            slopes.append(1.0)
            for i in te:
                preds[i] = mu0 - costs[i]
        else:
            mc = mean([costs[i] for i in tr])
            my = mean([y_bars[i] for i in tr])
            num = sum((costs[i] - mc) * (y_bars[i] - my) for i in tr)
            den = sum((costs[i] - mc) ** 2 for i in tr)
            b = -num / den if den > 1e-12 else 1.0
            a = my + b * mc
            slopes.append(b)
            for i in te:
                preds[i] = a - b * costs[i]
    return preds, mean(slopes)


def bootstrap_ci(values, stat_fn, n_boot=10000, seed=20261226):
    rng = random.Random(seed)
    n = len(values)
    stats = []
    for _ in range(n_boot):
        idx = [rng.randrange(n) for _ in range(n)]
        stats.append(stat_fn(idx))
    stats.sort()
    lo = stats[int(0.025 * n_boot)]
    hi = stats[int(0.975 * n_boot)]
    return lo, hi


def analyze_horizon(recs, T):
    k_key4 = f"h4_d{T}"
    k_key9 = f"h9_d{T}"
    N = len(recs)
    K = len(recs[0][k_key4])

    y4 = [mean(r[k_key4]) for r in recs]
    s4 = [sample_var(r[k_key4]) for r in recs]
    y9 = [mean(r[k_key9]) for r in recs]
    s9 = [sample_var(r[k_key9]) for r in recs]
    ds = [s4[i] - s9[i] for i in range(N)]

    irred9 = mean(s9)
    irred4 = mean(s4)
    h59 = mean(ds)
    sig4 = sample_var(y4) - irred4 / K

    ci_irred9 = bootstrap_ci(s9, lambda idx: mean([s9[i] for i in idx]))
    ci_h59 = bootstrap_ci(ds, lambda idx: mean([ds[i] for i in idx]))
    ci_sig4 = bootstrap_ci(
        y4,
        lambda idx: sample_var([y4[i] for i in idx]) - mean([s4[i] for i in idx]) / K,
    )

    # Group folds by game seed so boards from the same game never leak across folds!
    seeds = sorted(set(r["seed"] for r in recs))
    seed_to_fold = {s: i % 5 for i, s in enumerate(seeds)}
    folds = [seed_to_fold[r["seed"]] for r in recs]

    print(f"\n================ HORIZON T = {T} LOCKS (N={N}, K={K}, games={len(seeds)}) ================")
    print(f"  mean(D_{T}) H4={mean(y4):.3f}  H9={mean(y9):.3f}")
    print(f"  Irreducible noise (9-hole)  s9^2      : {irred9:.4f}  95% CI [{ci_irred9[0]:.4f}, {ci_irred9[1]:.4f}]  (SD={math.sqrt(max(0,irred9)):.3f})")
    print(f"  Hole 5..9 blindness var   s4^2 - s9^2 : {h59:+.4f}  95% CI [{ci_h59[0]:+.4f}, {ci_h59[1]:+.4f}]  (SD={math.sqrt(max(0,h59)):.3f})")
    print(f"  Irreducible noise (4-hole)  s4^2      : {irred4:.4f}  (SD={math.sqrt(max(0,irred4)):.3f})")
    print(f"  Predictable signal Var(V*(s4))        : {sig4:.4f}  95% CI [{ci_sig4[0]:.4f}, {ci_sig4[1]:.4f}]  (SD={math.sqrt(max(0,sig4)):.3f})")

    out_net_unit = None
    out_net_aff = None
    for name, key in [("flux", "c_flux"), ("flux+leaf", "c_leaf"), ("flux+leaf+net", "c_net")]:
        costs = [r[key] for r in recs]
        for mode, affine in [("unit-slope", False), ("affine-OOF", True)]:
            preds, slope = oof_calibrate(costs, y4, folds, affine=affine)
            sq_err = [(y4[i] - preds[i]) ** 2 for i in range(N)]
            u_bias = [sq_err[i] - s4[i] / K for i in range(N)]
            # Total per-rollout MSE = E[(D_{i,k} - pred_i)^2] = E[(y4_i - pred_i)^2 + (K-1)/K * s4_i]
            tot_mse = mean([sq_err[i] + (K - 1) / K * s4[i] for i in range(N)])
            bias2 = mean(u_bias)
            r2_bayes = 1.0 - bias2 / sig4 if sig4 > 0 else 0.0
            ci_b2 = bootstrap_ci(u_bias, lambda idx: mean([u_bias[i] for i in idx]))
            ci_r2 = bootstrap_ci(
                u_bias,
                lambda idx: 1.0
                - mean([u_bias[i] for i in idx])
                / max(1e-9, sample_var([y4[i] for i in idx]) - mean([s4[i] for i in idx]) / K),
            )
            rmse_b = math.sqrt(max(0.0, bias2))
            irred_pct = 100.0 * irred4 / tot_mse
            print(
                f"  {name:14s} [{mode:10s}, b={slope:.3f}]  totMSE={tot_mse:.4f} (irred4={irred_pct:4.1f}%)  "
                f"Bias^2={bias2:+.4f} [{ci_b2[0]:+.4f}, {ci_b2[1]:+.4f}] (RMSE={rmse_b:.3f})  "
                f"R2_Bayes={r2_bayes:.4f} [{ci_r2[0]:.4f}, {ci_r2[1]:.4f}]"
            )
            if name == "flux+leaf+net" and not affine:
                out_net_unit = (preds, y4, s4, folds, bias2, sig4)
            if name == "flux+leaf+net" and affine:
                out_net_aff = (preds, y4, s4, folds, bias2, sig4)
    return out_net_unit, out_net_aff


def ridge_audit(recs, preds, y4, s4, folds, base_bias2, label):
    N = len(recs)
    K = len(recs[0]["h4_d24"])
    resid = [y4[i] - preds[i] for i in range(N)]
    all_f4 = [extract_features(r)[0] for r in recs]
    all_f5 = [extract_features(r)[1] for r in recs]
    names = [k for k, _ in all_f4[0]]
    p = len(names)
    X = [[v for _, v in row] for row in all_f4]

    print(f"\n--- Structural Residual Audit ({label}, base Bias^2={base_bias2:+.4f}) ---")
    # Univariate correlations with residual
    rm = mean(resid)
    rsd = math.sqrt(sample_var(resid))
    corrs = []
    for j, nm in enumerate(names):
        col = [X[i][j] for i in range(N)]
        cm = mean(col)
        csd = math.sqrt(sample_var(col))
        r = sum((col[i] - cm) * (resid[i] - rm) for i in range(N)) / ((N - 1) * csd * rsd) if csd > 1e-12 else 0.0
        tstat = r * math.sqrt((N - 2) / max(1e-12, 1.0 - r * r))
        corrs.append((abs(r), r, tstat, nm))
    # Also oracle 5th-hole features
    for j, nm in enumerate([k for k, _ in all_f5[0]]):
        col = [all_f5[i][j][1] for i in range(N)]
        cm = mean(col)
        csd = math.sqrt(sample_var(col))
        r = sum((col[i] - cm) * (resid[i] - rm) for i in range(N)) / ((N - 1) * csd * rsd) if csd > 1e-12 else 0.0
        tstat = r * math.sqrt((N - 2) / max(1e-12, 1.0 - r * r))
        corrs.append((abs(r), r, tstat, nm))

    corrs.sort(reverse=True)
    print("  Top 10 univariate correlations with residual (D_bar - V_hat_net):")
    for _, r, tstat, nm in corrs[:10]:
        print(f"    {nm:18s}  r={r:+.4f}  t={tstat:+.2f}")

    # 5-fold game-grouped CV Ridge regression on 24 s4 features
    best_lam = None
    best_b2 = 1e9
    best_preds = None
    for lam in [1.0, 10.0, 30.0, 100.0, 300.0, 1000.0]:
        oof = [0.0] * N
        for f in range(5):
            tr = [i for i in range(N) if folds[i] != f]
            te = [i for i in range(N) if folds[i] == f]
            mu = [mean([X[i][j] for i in tr]) for j in range(p)]
            sd = [math.sqrt(sample_var([X[i][j] for i in tr])) or 1.0 for j in range(p)]
            ym = mean([resid[i] for i in tr])
            # Build normal equations (Z^T Z + lam I) w = Z^T (y - ym)
            A = [[0.0] * p for _ in range(p)]
            b = [0.0] * p
            for i in tr:
                z = [(X[i][j] - mu[j]) / sd[j] for j in range(p)]
                yi = resid[i] - ym
                for j in range(p):
                    b[j] += z[j] * yi
                    zj = z[j]
                    for k in range(p):
                        A[j][k] += zj * z[k]
            for j in range(p):
                A[j][j] += lam
            w = solve_linear(A, b)
            for i in te:
                z = [(X[i][j] - mu[j]) / sd[j] for j in range(p)]
                oof[i] = ym + sum(w[j] * z[j] for j in range(p))
        u_b = [(resid[i] - oof[i]) ** 2 - s4[i] / K for i in range(N)]
        b2 = mean(u_b)
        if b2 < best_b2:
            best_b2 = b2
            best_lam = lam
            best_preds = oof
    delta_b2 = base_bias2 - best_b2
    pct = 100.0 * delta_b2 / base_bias2 if base_bias2 > 1e-6 else 0.0
    u_diff = [
        ((resid[i]) ** 2 - (resid[i] - best_preds[i]) ** 2) for i in range(N)
    ]
    ci_delta = bootstrap_ci(u_diff, lambda idx: mean([u_diff[i] for i in idx]))
    print(
        f"  5-fold Ridge (24 s4 features, best lam={best_lam}): "
        f"new Bias^2={best_b2:+.4f}, reduction={delta_b2:+.4f} [{ci_delta[0]:+.4f}, {ci_delta[1]:+.4f}] ({pct:.1f}% of Bias^2)"
    )

    # Worst 5 over-estimated and 5 under-estimated boards
    order = sorted(range(N), key=lambda i: resid[i])
    print("  5 most OVER-estimated boards (net too optimistic, D_bar << V_hat):")
    for i in order[:5]:
        r = recs[i]
        print(
            f"    seed={r['seed']} lock={r['lock']:3d} rem={r['rem']:2d} "
            f"V_net={preds[i]:.2f} D_bar={y4[i]:.2f} resid={resid[i]:+.2f} "
            f"cells={bin(r['cap']).count('1'):2d} hand={r['hand']} holes={r['holes'][:4]}"
        )
    print("  5 most UNDER-estimated boards (net too pessimistic, D_bar >> V_hat):")
    for i in order[-5:][::-1]:
        r = recs[i]
        print(
            f"    seed={r['seed']} lock={r['lock']:3d} rem={r['rem']:2d} "
            f"V_net={preds[i]:.2f} D_bar={y4[i]:.2f} resid={resid[i]:+.2f} "
            f"cells={bin(r['cap']).count('1'):2d} hand={r['hand']} holes={r['holes'][:4]}"
        )


def main():
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("research/eval_bayes_decomp/results/boards_50.jsonl")
    recs = [json.loads(l) for l in path.open() if l.strip()]
    h4_dead = sum(r["h4_dead"] for r in recs)
    h9_dead = sum(r["h9_dead"] for r in recs)
    total_rollouts = len(recs) * len(recs[0]["h4_d24"])
    print(f"Loaded {len(recs)} boards from {path}")
    print(f"Overflow/dead rollouts: H4={h4_dead}/{total_rollouts} ({100*h4_dead/total_rollouts:.3f}%), H9={h9_dead}/{total_rollouts} ({100*h9_dead/total_rollouts:.3f}%)")

    for T in [16, 24, 32]:
        u_net, a_net = analyze_horizon(recs, T)
        if T == 24:
            preds_u, y4, s4, folds, b2_u, _ = u_net
            preds_a, _, _, _, b2_a, _ = a_net
            ridge_audit(recs, preds_u, y4, s4, folds, b2_u, "T=24 unit-slope")
            ridge_audit(recs, preds_a, y4, s4, folds, b2_a, "T=24 affine-OOF")


if __name__ == "__main__":
    main()
