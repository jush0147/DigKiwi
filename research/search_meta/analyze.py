#!/usr/bin/env python3
"""Reproducible Leave-One-Game-Out (10-fold GroupKFold) analysis of meta_400.jsonl.

Pure Python standard library (zero external dependencies). Evaluates whether
22 zero-cost search-tree & root-geometry meta-features from wide_v2_48_net can
predict non-clairvoyant Eval Oracle value differences (oracle_dv = m1 - m0,
positive = rank-1 move beats rank-0 move).
"""

import json
import math
import pathlib
import random


DATA_PATH = pathlib.Path(__file__).with_name("meta_400.jsonl")


def load_data():
    rows = [json.loads(line) for line in DATA_PATH.read_text().splitlines() if line.strip()]
    feat_names = sorted(rows[0]["f"].keys())
    X = [[float(r["f"][k]) for k in feat_names] for r in rows]
    y = [float(r["oracle_dv"]) for r in rows]
    dd = [float(r["oracle_dd"]) for r in rows]
    gap = [float(r["f"]["gap_milli"]) / 1000.0 for r in rows]
    bias = [yi + gi for yi, gi in zip(y, gap)]
    seeds = [int(r["seed"]) for r in rows]
    ovf = sum(int(r["oracle_ovf"]) for r in rows)
    return rows, feat_names, X, y, dd, gap, bias, seeds, ovf


def mean(vals):
    return sum(vals) / len(vals)


def std(vals, m=None):
    if m is None:
        m = mean(vals)
    return math.sqrt(sum((v - m) ** 2 for v in vals) / len(vals))


def pearson_r_t(a, b):
    ma = mean(a)
    mb = mean(b)
    sa = std(a, ma)
    sb = std(b, mb)
    if sa < 1e-12 or sb < 1e-12:
        return 0.0, 0.0
    cov = sum((x - ma) * (y - mb) for x, y in zip(a, b)) / len(a)
    r = cov / (sa * sb)
    n = len(a)
    t = r * math.sqrt((n - 2) / max(1e-12, 1.0 - r * r))
    return r, t


def cluster_bootstrap_ci(gains, seeds, n_boot=4000, rng_seed=42):
    """Cluster bootstrap 95% CI resampling whole games (seeds)."""
    rng = random.Random(rng_seed)
    uniq = sorted(set(seeds))
    groups = [[g for g, s in zip(gains, seeds) if s == u] for u in uniq]
    n_g = len(groups)
    means = []
    for _ in range(n_boot):
        total = 0.0
        cnt = 0
        for _ in range(n_g):
            grp = groups[rng.randrange(n_g)]
            total += sum(grp)
            cnt += len(grp)
        means.append(total / cnt)
    means.sort()
    lo = means[int(0.025 * n_boot)]
    hi = means[int(0.975 * n_boot)]
    return mean(gains), lo, hi


def solve_linear(A, b):
    """Gaussian elimination with partial pivoting for small dense linear systems."""
    n = len(b)
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(M[r][col]))
        M[col], M[piv] = M[piv], M[col]
        denom = M[col][col]
        if abs(denom) < 1e-15:
            continue
        for r in range(col + 1, n):
            fac = M[r][col] / denom
            if fac == 0.0:
                continue
            for c in range(col, n + 1):
                M[r][c] -= fac * M[col][c]
    x = [0.0] * n
    for r in range(n - 1, -1, -1):
        s = M[r][n] - sum(M[r][c] * x[c] for c in range(r + 1, n))
        x[r] = s / M[r][r] if abs(M[r][r]) > 1e-15 else 0.0
    return x


def ridge_logo_oof(X, cols, y, seeds, lam):
    """Leave-One-Game-Out standardized Ridge regression with unpenalized intercept."""
    uniq = sorted(set(seeds))
    oof = [0.0] * len(y)
    d = len(cols)
    for u in uniq:
        tr_idx = [i for i, s in enumerate(seeds) if s != u]
        te_idx = [i for i, s in enumerate(seeds) if s == u]
        mus = [mean([X[i][c] for i in tr_idx]) for c in cols]
        sds = [std([X[i][c] for i in tr_idx], mus[j]) for j, c in enumerate(cols)]
        sds = [s if s > 1e-12 else 1.0 for s in sds]
        Xtr = [[(X[i][c] - mus[j]) / sds[j] for j, c in enumerate(cols)] for i in tr_idx]
        Xte = [[(X[i][c] - mus[j]) / sds[j] for j, c in enumerate(cols)] for i in te_idx]
        ytr = [y[i] for i in tr_idx]
        ym = mean(ytr)
        # Normal equations: (X^T X + lam I) w = X^T (y - ym)
        A = [[0.0] * d for _ in range(d)]
        rhs = [0.0] * d
        for row, yi in zip(Xtr, ytr):
            yc = yi - ym
            for j in range(d):
                rj = row[j]
                rhs[j] += rj * yc
                Aj = A[j]
                for k in range(d):
                    Aj[k] += rj * row[k]
        for j in range(d):
            A[j][j] += lam
        w = solve_linear(A, rhs)
        for idx_te, row in zip(te_idx, Xte):
            oof[idx_te] = ym + sum(wj * xj for wj, xj in zip(w, row))
    return oof


def quantile_grid(vals, n_q=9):
    sv = sorted(vals)
    n = len(sv)
    pts = []
    for k in range(1, n_q + 1):
        p = 0.1 + 0.8 * (k - 1) / max(1, n_q - 1)
        pos = min(n - 1, max(0, int(round(p * (n - 1)))))
        pts.append(sv[pos])
    return sorted(set(pts))


def gbdt_stumps_logo_oof(X, cols, y, seeds, n_rounds=30, lr=0.05):
    """Leave-One-Game-Out 1D decision-stump GBDT (depth-1 trees)."""
    uniq = sorted(set(seeds))
    oof = [0.0] * len(y)
    d = len(cols)
    for u in uniq:
        tr_idx = [i for i, s in enumerate(seeds) if s != u]
        te_idx = [i for i, s in enumerate(seeds) if s == u]
        n_tr = len(tr_idx)
        Xtr_cols = [[X[i][c] for i in tr_idx] for c in cols]
        Xte_cols = [[X[i][c] for i in te_idx] for c in cols]
        ytr = [y[i] for i in tr_idx]
        ym = mean(ytr)
        pred_tr = [ym] * n_tr
        pred_te = [ym] * len(te_idx)
        grids = [quantile_grid(col) for col in Xtr_cols]
        for _ in range(n_rounds):
            res = [yi - pi for yi, pi in zip(ytr, pred_tr)]
            best_loss = float("inf")
            best_stump = None
            for j in range(d):
                col = Xtr_cols[j]
                for thr in grids[j]:
                    s_l = 0.0
                    c_l = 0
                    s_r = 0.0
                    c_r = 0
                    for v, r in zip(col, res):
                        if v <= thr:
                            s_l += r
                            c_l += 1
                        else:
                            s_r += r
                            c_r += 1
                    if c_l < 15 or c_r < 15:
                        continue
                    vl = s_l / c_l
                    vr = s_r / c_r
                    # SSE reduction is proportional to -(c_l*vl^2 + c_r*vr^2)
                    loss = -(c_l * vl * vl + c_r * vr * vr)
                    if loss < best_loss:
                        best_loss = loss
                        best_stump = (j, thr, vl, vr)
            if best_stump is None:
                break
            j, thr, vl, vr = best_stump
            col_tr = Xtr_cols[j]
            for i in range(n_tr):
                pred_tr[i] += lr * (vl if col_tr[i] <= thr else vr)
            col_te = Xte_cols[j]
            for i in range(len(te_idx)):
                pred_te[i] += lr * (vl if col_te[i] <= thr else vr)
        for idx_te, p in zip(te_idx, pred_te):
            oof[idx_te] = p
    return oof


def summarize_oof(name, oof, y, seeds):
    r, t = pearson_r_t(oof, y)
    ym = mean(y)
    ss_res = sum((yi - pi) ** 2 for yi, pi in zip(y, oof))
    ss_tot = sum((yi - ym) ** 2 for yi in y)
    r2 = 1.0 - ss_res / ss_tot
    gains = [yi if pi > 0.0 else 0.0 for yi, pi in zip(y, oof)]
    flips_y = [yi for yi, pi in zip(y, oof) if pi > 0.0]
    n_flips = len(flips_y)
    win_rate = (sum(1 for v in flips_y if v > 0.0) / n_flips) if n_flips else 0.0
    mean_g, lo, hi = cluster_bootstrap_ci(gains, seeds)
    print(
        f"{name:40s} | r={r:+.4f} (t={t:+.2f}) | R2={r2:+.4f} | "
        f"flips={n_flips:3d} (win={win_rate*100:4.1f}%) | "
        f"gain={mean_g:+.4f} [{lo:+.4f}, {hi:+.4f}]"
    )


def main():
    rows, feat_names, X, y, dd, gap, bias, seeds, ovf = load_data()
    uniq_seeds = sorted(set(seeds))
    print(f"Dataset: N={len(rows)} close decisions across {len(uniq_seeds)} games, total oracle_ovf={ovf}")
    print(
        f"Oracle dv (m1 - m0): mean={mean(y):+.4f}, sd={std(y):.4f}, "
        f"frac(m1>m0)={sum(1 for v in y if v > 0)/len(y)*100:.1f}%"
    )
    print(
        f"Oracle ceiling (flip iff m1>m0): "
        f"{mean([max(v, 0.0) for v in y]):+.4f} rows/close-dec"
    )
    print(f"Oracle dd (dug1 - dug0): mean={mean(dd):+.4f}, sd={std(dd):.4f}")
    print()

    print("=== Univariate Correlations with oracle_dv (y) and bias (y + gap) ===")
    uni = []
    for i, k in enumerate(feat_names):
        col = [row[i] for row in X]
        ry, ty = pearson_r_t(col, y)
        rb, tb = pearson_r_t(col, bias)
        uni.append((abs(ry), k, ry, ty, rb, tb))
    uni.sort(reverse=True)
    for _, k, ry, ty, rb, tb in uni:
        print(f"  {k:20s} | r(y)={ry:+.4f} (t={ty:+.2f}) | r(bias)={rb:+.4f} (t={tb:+.2f})")
    print()

    idx = {k: i for i, k in enumerate(feat_names)}
    all_cols = list(range(len(feat_names)))
    tree_cols = [
        idx[k]
        for k in [
            "gap_milli",
            "d_mean_credit",
            "d_std_credit",
            "d_p25_credit",
            "d_p50_credit",
            "d_p75_credit",
            "d_win_rate",
            "d_zero_rate",
            "d_prefix_bonus",
            "d_clair_uplift",
            "beat_rate_1_over_0",
            "tie_rate",
            "n_close_roots",
        ]
    ]
    tree_core_cols = [
        idx[k]
        for k in [
            "gap_milli",
            "d_prefix_bonus",
            "d_clair_uplift",
            "beat_rate_1_over_0",
            "d_zero_rate",
        ]
    ]
    geom_cols = [
        idx[k]
        for k in [
            "gap_milli",
            "d_dug",
            "d_cap_cells",
            "d_cap_high",
            "d_hole0_cov",
            "d_holes_cov4",
        ]
    ]
    dig_cols = [
        idx[k]
        for k in [
            "gap_milli",
            "d_dug",
            "d_refills",
            "unseen_x_ddug",
        ]
    ]

    print("=== 10-Fold Leave-One-Game-Out (GroupKFold) OOF Models ===")
    for lam in (10.0, 100.0, 500.0, 1500.0):
        oof = ridge_logo_oof(X, all_cols, y, seeds, lam)
        summarize_oof(f"All 22 Ridge (lam={lam:.0f})", oof, y, seeds)

    oof_gbdt = gbdt_stumps_logo_oof(X, all_cols, y, seeds, n_rounds=30, lr=0.05)
    summarize_oof("All 22 GBDT-Stumps (30r, lr=0.05)", oof_gbdt, y, seeds)

    oof_tree_all = ridge_logo_oof(X, tree_cols, y, seeds, 300.0)
    summarize_oof("Search-tree 13f Ridge (lam=300)", oof_tree_all, y, seeds)

    oof_tree_core = ridge_logo_oof(X, tree_core_cols, y, seeds, 100.0)
    summarize_oof("Search-tree core 5f Ridge (lam=100)", oof_tree_core, y, seeds)

    oof_geom = ridge_logo_oof(X, geom_cols, y, seeds, 100.0)
    summarize_oof("Geometry-only 6f Ridge (lam=100)", oof_geom, y, seeds)

    oof_dig = ridge_logo_oof(X, dig_cols, y, seeds, 100.0)
    summarize_oof("Dig+Refill+Unseen 4f Ridge (lam=100)", oof_dig, y, seeds)

    print("\n=== Geometry-only 6f Ridge Threshold Sweep (OOF) ===")
    for thr in (0.0, 0.01, 0.02, 0.03, 0.05):
        gains = [yi if pi > thr else 0.0 for yi, pi in zip(y, oof_geom)]
        flips_y = [yi for yi, pi in zip(y, oof_geom) if pi > thr]
        n_flips = len(flips_y)
        win_rate = (sum(1 for v in flips_y if v > 0.0) / n_flips) if n_flips else 0.0
        mean_g, lo, hi = cluster_bootstrap_ci(gains, seeds)
        print(
            f"  thr > {thr:.2f} | flips={n_flips:3d} (win={win_rate*100:4.1f}%) | "
            f"gain={mean_g:+.4f} [{lo:+.4f}, {hi:+.4f}]"
        )


if __name__ == "__main__":
    main()
