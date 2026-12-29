#!/usr/bin/env python3
"""
Exact Renewal-Reward Optimal Stopping (Soft-Bound) DP Solver & Calibration.
Pure Python stdlib (no numpy/scipy required).

Theory:
  Let X_t = t + R_hat(d_t, w_t) = E[N | F_t] be the martingale expected-finish process
  where N is the final 100L piece count, t is locks committed, d_t is lines dug, and
  w_t is V2 Wide 48 Net's zero-extra-cost 48-world 12-ply mean cost (rows).

  For target T and F4 restart overhead c0 (pieces-equivalent at 4 PPS):
    lambda* = max_tau P(N <= T, not stopped) / (c0 + E[tau])
  is the unique root of V_0(lambda) = E[U(0, X_0; lambda)] - lambda * c0 = 0, where:
    U(100, x) = 1[x <= T + 0.5]
    U(d, x) = max(0, -lambda * mu_d + E[U(d+1, x + eps_d)]),  eps_d ~ N(0, dv_d).
"""
import csv
import json
import math
import sys
from collections import defaultdict


def normal_cdf(z):
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def ols_fit(xs, ys):
    """Fit y = X @ beta via normal equations (Gaussian elimination), returns beta."""
    n = len(ys)
    p = len(xs[0])
    A = [[0.0] * (p + 1) for _ in range(p)]
    for row, y in zip(xs, ys):
        for i in range(p):
            A[i][p] += row[i] * y
            for j in range(p):
                A[i][j] += row[i] * row[j]
    # Gauss-Jordan with partial pivoting
    for i in range(p):
        piv = max(range(i, p), key=lambda r: abs(A[r][i]))
        A[i], A[piv] = A[piv], A[i]
        div = A[i][i]
        for j in range(i, p + 1):
            A[i][j] /= div
        for r in range(p):
            if r != i:
                f = A[r][i]
                for j in range(i, p + 1):
                    A[r][j] -= f * A[i][j]
    return [A[i][p] for i in range(p)]


def load_data(sum_paths, trace_paths):
    games = {}
    for p in sum_paths:
        with open(p) as f:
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
        with open(p) as f:
            for r in csv.DictReader(f):
                s = int(r["seed"])
                if s in games:
                    wc_s = r["world_cost_milli"]
                    wc = float("nan") if wc_s == "nan" else float(wc_s) / 1000.0
                    games[s]["trace"].append(
                        (
                            int(r["lock"]),
                            int(r["dug"]),
                            wc,
                            int(r["cap_cells"]),
                            int(r["cap_height"]),
                        )
                    )
    return games


def calibrate(games):
    """Calibrate pace-only (M1) and pace+world_cost (M2) predictors and variance curves."""
    valid = [g for g in games.values() if g["topout"] == 0 and g["trace"]]
    n_games = len(valid)
    locks_all = [g["locks"] for g in valid]
    mu0 = sum(locks_all) / n_games
    var0 = sum((x - mu0) ** 2 for x in locks_all) / (n_games - 1)

    # 1. Collect per-dug stats (first lock reaching each dug d)
    first_at_d = defaultdict(list)  # d -> list of (lock, N, wc, cells)
    for g in valid:
        N = g["locks"]
        seen_d = set()
        for lock, d, wc, cells, h in g["trace"]:
            if d >= 100:
                continue
            if d not in seen_d:
                seen_d.add(d)
                first_at_d[d].append((lock, N, wc, cells))

    # Fit OLS on first_at_d (d <= 85, finite world_cost) for R = N - lock_d
    X_pace, X_cost, Y_rem = [], [], []
    for d in range(86):
        rem = float(100 - d)
        for lock, N, wc, cells in first_at_d[d]:
            if not math.isnan(wc):
                X_pace.append([1.0, rem])
                X_cost.append([1.0, rem, wc])
                Y_rem.append(float(N - lock))

    beta_pace = ols_fit(X_pace, Y_rem)  # [b0, b1]
    beta_cost = ols_fit(X_cost, Y_rem)  # [a0, a1, a2]

    # Endgame (d > 85): fit pace-only on first_at_d
    X_eg, Y_eg = [], []
    for d in range(86, 100):
        rem = float(100 - d)
        for lock, N, wc, cells in first_at_d[d]:
            X_eg.append([1.0, rem])
            Y_eg.append(float(N - lock))
    beta_eg = ols_fit(X_eg, Y_eg)

    # Compute mean locks per dug line mu_d (from first-visit differences)
    mean_first_lock = {}
    for d in range(100):
        vals = [x[0] for x in first_at_d[d]]
        mean_first_lock[d] = sum(vals) / len(vals) if vals else d * (mu0 / 100.0)
    mu_d = []
    for d in range(99):
        step = max(0.5, mean_first_lock[d + 1] - mean_first_lock[d])
        mu_d.append(step)
    mu_d.append(max(0.5, mu0 - mean_first_lock[99]))
    # Renormalize mu_d slightly so sum(mu_d) == mu0 exactly
    s_mu = sum(mu_d)
    mu_d = [x * (mu0 / s_mu) for x in mu_d]

    def pred_rem_pace(d):
        if d >= 100:
            return 0.0
        if d <= 85:
            return beta_pace[0] + beta_pace[1] * (100 - d)
        return beta_eg[0] + beta_eg[1] * (100 - d)

    def pred_rem_cost(d, wc):
        if d >= 100:
            return 0.0
        if d <= 85 and not math.isnan(wc):
            return beta_cost[0] + beta_cost[1] * (100 - d) + beta_cost[2] * wc
        return pred_rem_pace(d)

    # Residual variance v(d) = E[(N - X_t)^2 | d] for M1 and M2
    raw_v_pace = []
    raw_v_cost = []
    for d in range(100):
        ep, ec = [], []
        for lock, N, wc, cells in first_at_d[d]:
            xp = lock + pred_rem_pace(d)
            xc = lock + pred_rem_cost(d, wc)
            ep.append((N - xp) ** 2)
            ec.append((N - xc) ** 2)
        raw_v_pace.append(sum(ep) / len(ep) if ep else var0 * (100 - d) / 100.0)
        raw_v_cost.append(sum(ec) / len(ec) if ec else var0 * (100 - d) / 100.0)

    # Fit smooth monotone variance schedule v(d) = var_d using linear slope (or isotonic smoothing)
    # Fit v(d) = c * (100 - d) on d in [0..95] and check R^2 vs raw_v
    def smooth_var(raw_v):
        # Monotone non-increasing smoothing with exact endpoint v(100) = 0
        # Fit simple 2-param curve: v(d) = s1 * (100 - d) + s2 * (100 - d)^2 / 100, forced monotone
        xs = [[float(100 - d), float((100 - d) ** 2) / 100.0] for d in range(100)]
        coef = ols_fit(xs, raw_v)
        out = []
        for d in range(100):
            r = 100.0 - d
            v = coef[0] * r + coef[1] * r * r / 100.0
            out.append(max(0.05, v))
        out.append(0.0)
        # Enforce strict monotone decrease
        for d in range(99, -1, -1):
            if out[d] < out[d + 1] + 0.01:
                out[d] = out[d + 1] + 0.01
        return out, coef

    v_pace, vc_pace = smooth_var(raw_v_pace)
    v_cost, vc_cost = smooth_var(raw_v_cost)

    # Check martingale drift & lag-1 autocorrelation of dX across dug lines (d=5..80)
    drifts_p, drifts_c = [], []
    corrs_c = []
    for g in valid:
        N = g["locks"]
        by_d = {}
        for lock, d, wc, cells, h in g["trace"]:
            if d not in by_d:
                by_d[d] = (lock, wc)
        dxs_c = []
        for d in range(5, 80):
            if d in by_d and (d + 1) in by_d:
                l0, w0 = by_d[d]
                l1, w1 = by_d[d + 1]
                drifts_p.append((l1 + pred_rem_pace(d + 1)) - (l0 + pred_rem_pace(d)))
                dx = (l1 + pred_rem_cost(d + 1, w1)) - (l0 + pred_rem_cost(d, w0))
                drifts_c.append(dx)
                dxs_c.append(dx)
        for i in range(len(dxs_c) - 1):
            corrs_c.append((dxs_c[i], dxs_c[i + 1]))

    mean_dx_c = sum(drifts_c) / len(drifts_c)
    mx = sum(a for a, _ in corrs_c) / len(corrs_c)
    my = sum(b for _, b in corrs_c) / len(corrs_c)
    cov = sum((a - mx) * (b - my) for a, b in corrs_c)
    vx = math.sqrt(sum((a - mx) ** 2 for a, _ in corrs_c))
    vy = math.sqrt(sum((b - my) ** 2 for _, b in corrs_c))
    lag1_r = cov / (vx * vy) if vx > 0 and vy > 0 else 0.0

    # Variance reduction at mid-game (d = 20..70)
    mid_vp = sum(raw_v_pace[20:70]) / 50.0
    mid_vc = sum(raw_v_cost[20:70]) / 50.0

    return {
        "n_games": n_games,
        "mu0": mu0,
        "sd0": math.sqrt(var0),
        "var0": var0,
        "beta_pace": beta_pace,
        "beta_cost": beta_cost,
        "beta_eg": beta_eg,
        "mu_d": mu_d,
        "v_pace": v_pace,
        "v_cost": v_cost,
        "raw_v_pace": raw_v_pace,
        "raw_v_cost": raw_v_cost,
        "mid_var_reduction_pct": 100.0 * (1.0 - mid_vc / mid_vp),
        "martingale_mean_dx_cost": mean_dx_c,
        "lag1_autocorr_cost": lag1_r,
    }


def make_kernel(dv, dx):
    sd = math.sqrt(max(dv, 1e-6))
    half = max(1, int(math.ceil(3.8 * sd / dx)))
    ks = list(range(-half, half + 1))
    ws = [math.exp(-0.5 * ((k * dx) / sd) ** 2) for k in ks]
    s = sum(ws)
    return [(k, w / s) for k, w in zip(ks, ws)]


def solve_optimal_stopping(target, c0, mu0, mu_d, v_sched, dx=0.2, x_min=144.0, x_max=208.0):
    """
    Exact Renewal-Reward Bellman DP via bisection on lambda.
    Returns dict with lambda_star, thresholds L*(d) for d=0..99, and predicted
    hit_prob, retention, expected_tau, multiplier.
    """
    n_grid = int(round((x_max - x_min) / dx)) + 1
    xs = [x_min + i * dx for i in range(n_grid)]
    kernels = [make_kernel(v_sched[d] - v_sched[d + 1], dx) for d in range(100)]

    i0 = int(round((mu0 - x_min) / dx))
    i0 = max(0, min(n_grid - 1, i0))

    p_full = normal_cdf((target + 0.5 - mu0) / math.sqrt(v_sched[0]))
    lam_full = p_full / (c0 + mu0)

    def eval_lambda(lam):
        U = [1.0 if x <= target + 0.5 else 0.0 for x in xs]
        thresh = [0.0] * 100
        for d in range(99, -1, -1):
            kern = kernels[d]
            cost = lam * mu_d[d]
            U_new = [0.0] * n_grid
            # Monotone pruning: once Q_vals drops to <= 0, all larger x are also <= 0
            th = x_min - 1.0
            prev_q = None
            for i in range(n_grid):
                acc = 0.0
                for k, w in kern:
                    j = i + k
                    if j < 0:
                        j = 0
                    elif j >= n_grid:
                        j = n_grid - 1
                    acc += w * U[j]
                q = acc - cost
                if q > 0.0:
                    U_new[i] = q
                    prev_q = q
                else:
                    if prev_q is not None and prev_q > 0.0:
                        frac = prev_q / (prev_q - q)
                        th = xs[i - 1] + frac * dx
                    break
            else:
                if prev_q is not None and prev_q > 0.0:
                    th = x_max
            thresh[d] = th
            U = U_new
        return U[i0] - lam * c0, thresh

    lo = lam_full * 0.5
    hi = max(lam_full * 40.0, 1e-12)
    while eval_lambda(hi)[0] > 0.0:
        hi *= 2.0
    for _ in range(30):
        mid = 0.5 * (lo + hi)
        val, _ = eval_lambda(mid)
        if val > 0.0:
            lo = mid
        else:
            hi = mid
    lam_star = 0.5 * (lo + hi)
    _, thresh = eval_lambda(lam_star)

    # Forward propagate density from d=0 (point mass at mu0) to compute exact DP-predicted
    # hit_prob, retention, E[tau], and multiplier.
    P = [0.0] * n_grid
    P[i0] = 1.0
    e_tau = 0.0
    for d in range(100):
        # Stop wherever x > thresh[d]
        surv = 0.0
        for i in range(n_grid):
            if xs[i] > thresh[d]:
                P[i] = 0.0
            else:
                surv += P[i]
        e_tau += surv * mu_d[d]
        # Convolve surviving mass to d+1
        P_next = [0.0] * n_grid
        kern = kernels[d]
        for i in range(n_grid):
            pi = P[i]
            if pi == 0.0:
                continue
            for k, w in kern:
                j = i + k
                if j < 0:
                    j = 0
                elif j >= n_grid:
                    j = n_grid - 1
                P_next[j] += pi * w
        P = P_next

    p_hit = sum(P[i] for i in range(n_grid) if xs[i] <= target + 0.5)
    lam_check = p_hit / (c0 + e_tau)
    return {
        "target": target,
        "c0": c0,
        "p_full_gauss": p_full,
        "p_hit_dp": p_hit,
        "retention_dp": p_hit / p_full if p_full > 0 else 0.0,
        "e_tau_dp": e_tau,
        "lam_full": lam_full,
        "lam_star": lam_star,
        "lam_check": lam_check,
        "mult_dp": lam_check / lam_full if lam_full > 0 else 1.0,
        "thresholds": [round(t, 4) for t in thresh],
    }


def eval_policies_on_games(games, cal, dp_pace, dp_cost, target, c0, const_cutoffs=None):
    """Evaluate Full, Det-Bound, Constant Cutoff, DP-Pace, DP-Cost on actual 100L trajectories."""
    valid = [g for g in games.values() if g["topout"] == 0 and g["trace"]]
    bp = cal["beta_pace"]
    bc = cal["beta_cost"]
    beg = cal["beta_eg"]

    def pred_p(d):
        return (bp[0] + bp[1] * (100 - d)) if d <= 85 else (beg[0] + beg[1] * (100 - d))

    def pred_c(d, wc):
        if d <= 85 and not math.isnan(wc):
            return bc[0] + bc[1] * (100 - d) + bc[2] * wc
        return pred_p(d)

    th_p = dp_pace["thresholds"]
    th_c = dp_cost["thresholds"]

    def run_policy(kind, param=None):
        hits = 0
        taus = []
        for g in valid:
            N = g["locks"]
            hit = 1 if N <= target else 0
            if kind == "full":
                taus.append(N)
                hits += hit
            elif kind == "det":
                ds = g["det"].get(target, 0)
                if ds > 0:
                    taus.append(ds)
                else:
                    taus.append(N)
                    hits += hit
            elif kind == "dp_pace":
                stopped = None
                last_d = -1
                for lock, d, wc, cells, h in g["trace"]:
                    if d < 100 and d != last_d:
                        last_d = d
                        if (lock + pred_p(d)) > th_p[d]:
                            stopped = lock
                            break
                if stopped is not None:
                    taus.append(stopped)
                else:
                    taus.append(N)
                    hits += hit
            elif kind == "dp_cost":
                stopped = None
                last_d = -1
                for lock, d, wc, cells, h in g["trace"]:
                    if d < 100 and d != last_d:
                        last_d = d
                        if (lock + pred_c(d, wc)) > th_c[d]:
                            stopped = lock
                            break
                if stopped is not None:
                    taus.append(stopped)
                else:
                    taus.append(N)
                    hits += hit
            elif kind == "dp_cost_lock":
                stopped = None
                for lock, d, wc, cells, h in g["trace"]:
                    if d < 100 and (lock + pred_c(d, wc)) > th_c[d]:
                        stopped = lock
                        break
                if stopped is not None:
                    taus.append(stopped)
                else:
                    taus.append(N)
                    hits += hit
            elif kind == "const_cost":
                stopped = None
                last_d = -1
                for lock, d, wc, cells, h in g["trace"]:
                    if d < 100 and d != last_d:
                        last_d = d
                        if (lock + pred_c(d, wc)) > param:
                            stopped = lock
                            break
                if stopped is not None:
                    taus.append(stopped)
                else:
                    taus.append(N)
                    hits += hit
        n = len(valid)
        mean_tau = sum(taus) / n
        hit_rate = hits / n
        tput = hit_rate / (c0 + mean_tau)
        return {
            "hits": hits,
            "n": n,
            "hit_rate": hit_rate,
            "mean_tau": mean_tau,
            "tput": tput,
            "taus": taus,
        }

    res = {
        "full": run_policy("full"),
        "det": run_policy("det"),
        "dp_pace": run_policy("dp_pace"),
        "dp_cost": run_policy("dp_cost"),
        "dp_cost_lock": run_policy("dp_cost_lock"),
    }
    if const_cutoffs:
        best_c = None
        for L in const_cutoffs:
            r = run_policy("const_cost", L)
            if best_c is None or r["tput"] > best_c[1]["tput"]:
                best_c = (L, r)
        res["const_best_L"] = best_c[0]
        res["const_best"] = best_c[1]
    return res


if __name__ == "__main__":
    if len(sys.argv) < 4:
        print("Usage: solve_dp.py SUM_CSVS TRACE_CSVS OUT_JSON")
        sys.exit(1)
    sum_paths = sys.argv[1].split(",")
    trace_paths = sys.argv[2].split(",")
    out_json = sys.argv[3]

    games = load_data(sum_paths, trace_paths)
    cal = calibrate(games)
    print(
        f"Calibrated on N={cal['n_games']} games: mu0={cal['mu0']:.3f}, sd0={cal['sd0']:.3f}"
    )
    print(f"  beta_pace (d<=85): {cal['beta_pace']}")
    print(f"  beta_cost (d<=85): {cal['beta_cost']}")
    print(f"  beta_eg   (d>85):  {cal['beta_eg']}")
    print(
        f"  Mid-game (d=20..70) residual variance reduction from world_cost: {cal['mid_var_reduction_pct']:.2f}%"
    )
    print(
        f"  Martingale check (cost): mean dX={cal['martingale_mean_dx_cost']:+.4f}, lag-1 r={cal['lag1_autocorr_cost']:+.4f}"
    )

    solutions = {"calibration": cal, "dp": {}}
    for T in [175, 172, 170, 165, 161, 156]:
        solutions["dp"][str(T)] = {}
        for c0 in [4, 8, 12, 16, 20]:
            dp_p = solve_optimal_stopping(T, c0, cal["mu0"], cal["mu_d"], cal["v_pace"])
            dp_c = solve_optimal_stopping(T, c0, cal["mu0"], cal["mu_d"], cal["v_cost"])
            solutions["dp"][str(T)][str(c0)] = {"pace": dp_p, "cost": dp_c}
            if c0 == 8:
                print(
                    f"  T={T:3d} (c0=8): DP-Pace mult={dp_p['mult_dp']:.2f}x (E[tau]={dp_p['e_tau_dp']:.1f}, ret={100*dp_p['retention_dp']:.1f}%)"
                    f" | DP-Cost mult={dp_c['mult_dp']:.2f}x (E[tau]={dp_c['e_tau_dp']:.1f}, ret={100*dp_c['retention_dp']:.1f}%)"
                )
    with open(out_json, "w") as f:
        json.dump(solutions, f, indent=2)
    print(f"Saved frozen DP solutions to {out_json}")
