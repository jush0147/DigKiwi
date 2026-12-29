#!/usr/bin/env python3
"""
3-Action Renewal-Reward Bellman DP: {Restart, Fast (V2 Wide 48 Net), Slow (V2 Wide 48 Luck)}.
Calibrates Slow's effective per-dug-line drift gain delta_d directly to match Opus #285's
measured 1.84x hit-rate multiplier at <=156 (when switched at expected <= 177, d <= 82),
then computes the exact optimal (Restart, Fast, Slow) phase diagram and records/hour
multiplier under i5-1135G7 timings (Fast = 0.254s/lock, Slow = 0.90s/lock -> kappa = 3.54).
"""
import json
import math
import sys

from solve_dp import make_kernel, normal_cdf


def eval_fixed_switch_no_restart(target, mu0, mu_d, v_sched, delta_per_line, switch_line=177.0, d_max_luck=82, dx=0.2, x_min=144.0, x_max=208.0):
    """Forward propagate with Fast when x > switch_line (or d > d_max_luck) and Slow when x <= switch_line (d <= d_max_luck)."""
    n_grid = int(round((x_max - x_min) / dx)) + 1
    xs = [x_min + i * dx for i in range(n_grid)]
    i0 = max(0, min(n_grid - 1, int(round((mu0 - x_min) / dx))))
    kernels_fast = [make_kernel(v_sched[d] - v_sched[d + 1], dx) for d in range(100)]

    # Shifted kernel for Slow: mean shift = -delta_per_line
    def make_shifted_kernel(dv, shift):
        sd = math.sqrt(max(dv, 1e-6))
        half = max(1, int(math.ceil((3.8 * sd + abs(shift)) / dx)))
        ks = list(range(-half, half + 1))
        ws = [math.exp(-0.5 * ((k * dx - shift) / sd) ** 2) for k in ks]
        s = sum(ws)
        return [(k, w / s) for k, w in zip(ks, ws)]

    kernels_slow = [make_shifted_kernel(v_sched[d] - v_sched[d + 1], -delta_per_line) for d in range(100)]

    P = [0.0] * n_grid
    P[i0] = 1.0
    slow_locks = 0.0
    for d in range(100):
        P_next = [0.0] * n_grid
        kf = kernels_fast[d]
        ks = kernels_slow[d]
        for i in range(n_grid):
            pi = P[i]
            if pi == 0.0:
                continue
            use_slow = (d <= d_max_luck) and (xs[i] <= switch_line)
            if use_slow:
                slow_locks += pi * mu_d[d]
                kern = ks
            else:
                kern = kf
            for k, w in kern:
                j = i + k
                if j < 0:
                    j = 0
                elif j >= n_grid:
                    j = n_grid - 1
                P_next[j] += pi * w
        P = P_next
    p_hit = sum(P[i] for i in range(n_grid) if xs[i] <= target + 0.5)
    return p_hit, slow_locks


def calibrate_luck_delta(target, target_mult, mu0, mu_d, v_sched, switch_line=177.0, d_max_luck=82):
    p_base, _ = eval_fixed_switch_no_restart(target, mu0, mu_d, v_sched, 0.0, switch_line, d_max_luck)
    lo, hi = 0.0, 0.08
    for _ in range(30):
        mid = 0.5 * (lo + hi)
        p_mid, _ = eval_fixed_switch_no_restart(target, mu0, mu_d, v_sched, mid, switch_line, d_max_luck)
        if p_mid / p_base < target_mult:
            lo = mid
        else:
            hi = mid
    delta = 0.5 * (lo + hi)
    p_fit, slow_locks = eval_fixed_switch_no_restart(target, mu0, mu_d, v_sched, delta, switch_line, d_max_luck)
    return delta, p_base, p_fit, slow_locks


def solve_3action_dp(target, c0, kappa, delta_per_line, mu0, mu_d, v_sched, allow_restart=True, d_max_luck=82, dx=0.2, x_min=144.0, x_max=208.0):
    n_grid = int(round((x_max - x_min) / dx)) + 1
    xs = [x_min + i * dx for i in range(n_grid)]
    i0 = max(0, min(n_grid - 1, int(round((mu0 - x_min) / dx))))
    kernels_fast = [make_kernel(v_sched[d] - v_sched[d + 1], dx) for d in range(100)]

    def make_shifted_kernel(dv, shift):
        sd = math.sqrt(max(dv, 1e-6))
        half = max(1, int(math.ceil((3.8 * sd + abs(shift)) / dx)))
        ks = list(range(-half, half + 1))
        ws = [math.exp(-0.5 * ((k * dx - shift) / sd) ** 2) for k in ks]
        s = sum(ws)
        return [(k, w / s) for k, w in zip(ks, ws)]

    kernels_slow = [make_shifted_kernel(v_sched[d] - v_sched[d + 1], -delta_per_line) for d in range(100)]
    p_full = normal_cdf((target + 0.5 - mu0) / math.sqrt(v_sched[0]))
    lam_full = p_full / (c0 + mu0)

    def eval_lambda(lam):
        U = [1.0 if x <= target + 0.5 else 0.0 for x in xs]
        actions = [[0] * n_grid for _ in range(100)]  # 0=stop, 1=fast, 2=slow
        for d in range(99, -1, -1):
            kf = kernels_fast[d]
            ks = kernels_slow[d]
            cf = lam * mu_d[d]
            cs = lam * kappa * mu_d[d]
            can_slow = d <= d_max_luck
            U_new = [0.0] * n_grid
            act_d = actions[d]
            for i in range(n_grid):
                ef = 0.0
                for k, w in kf:
                    j = i + k
                    if j < 0:
                        j = 0
                    elif j >= n_grid:
                        j = n_grid - 1
                    ef += w * U[j]
                qf = ef - cf
                qs = -1e9
                if can_slow:
                    es = 0.0
                    for k, w in ks:
                        j = i + k
                        if j < 0:
                            j = 0
                        elif j >= n_grid:
                            j = n_grid - 1
                        es += w * U[j]
                    qs = es - cs
                if allow_restart:
                    best = 0.0
                    a = 0
                    if qf > best:
                        best = qf
                        a = 1
                    if qs > best:
                        best = qs
                        a = 2
                    U_new[i] = best
                    act_d[i] = a
                else:
                    if qs > qf:
                        U_new[i] = qs
                        act_d[i] = 2
                    else:
                        U_new[i] = qf
                        act_d[i] = 1
            U = U_new
        return U[i0] - lam * c0, actions

    lo = lam_full * 0.5
    hi = max(lam_full * 60.0, 1e-12)
    while eval_lambda(hi)[0] > 0.0:
        hi *= 2.0
    for _ in range(30):
        mid = 0.5 * (lo + hi)
        if eval_lambda(mid)[0] > 0.0:
            lo = mid
        else:
            hi = mid
    lam_star = 0.5 * (lo + hi)
    _, actions = eval_lambda(lam_star)

    # Forward propagate to get exact hit_prob, fast_locks, slow_locks, effective time
    P = [0.0] * n_grid
    P[i0] = 1.0
    fast_locks = 0.0
    slow_locks = 0.0
    for d in range(100):
        P_next = [0.0] * n_grid
        kf = kernels_fast[d]
        ks = kernels_slow[d]
        act_d = actions[d]
        for i in range(n_grid):
            pi = P[i]
            if pi == 0.0:
                continue
            a = act_d[i]
            if a == 0:
                continue
            elif a == 1:
                fast_locks += pi * mu_d[d]
                kern = kf
            else:
                slow_locks += pi * mu_d[d]
                kern = ks
            for k, w in kern:
                j = i + k
                if j < 0:
                    j = 0
                elif j >= n_grid:
                    j = n_grid - 1
                P_next[j] += pi * w
        P = P_next

    p_hit = sum(P[i] for i in range(n_grid) if xs[i] <= target + 0.5)
    eff_time = c0 + fast_locks + kappa * slow_locks
    lam_check = p_hit / eff_time
    # Summarize boundaries (stop_th and slow_th at each d)
    stop_th = []
    slow_th = []
    for d in range(100):
        act_d = actions[d]
        s_max = max((xs[i] for i in range(n_grid) if act_d[i] > 0), default=x_min)
        l_max = max((xs[i] for i in range(n_grid) if act_d[i] == 2), default=x_min - 1.0)
        stop_th.append(round(s_max, 2))
        slow_th.append(round(l_max, 2))
    return {
        "target": target,
        "c0": c0,
        "kappa": kappa,
        "allow_restart": allow_restart,
        "p_hit": p_hit,
        "p_full": p_full,
        "fast_locks": fast_locks,
        "slow_locks": slow_locks,
        "eff_time": eff_time,
        "mult_vs_full_net": lam_check / lam_full,
        "stop_th": stop_th,
        "slow_th": slow_th,
    }


if __name__ == "__main__":
    dp_json = sys.argv[1]
    out_json = sys.argv[2]
    data = json.load(open(dp_json))
    cal = data["calibration"]
    mu0 = cal["mu0"]
    mu_d = cal["mu_d"]
    v_cost = cal["v_cost"]

    # Calibrate Slow (V2 Wide 48 Luck) to Opus #285's 1.84x at <=156 (switch <= 177, d <= 82)
    delta156, p_base, p_fit, slow_locks_ship = calibrate_luck_delta(156, 1.84, mu0, mu_d, v_cost, 177.0, 82)
    print(f"Calibrated Luck delta_per_line={delta156:.5f} rows/line (total={100*delta156:.2f} pcs if always on)")
    print(f"  Check shipped Luck (no restart, <=177): mult={p_fit/p_base:.3f}x, avg slow_locks={slow_locks_ship:.2f}")

    results = {"delta156": delta156, "shipped_luck_slow_locks": slow_locks_ship, "cases": {}}
    for c0 in [8, 12]:
        for kappa in [2.0, 3.54, 5.0]:
            # 1. Shipped Luck (no restart, fixed <=177)
            eff_ship = c0 + (mu0 - slow_locks_ship) + kappa * slow_locks_ship
            ship_mult = (p_fit / eff_ship) / (p_base / (c0 + mu0))
            # 2. DP-Cost Soft-Bound ONLY (Fast Net only)
            r_sb_only = solve_3action_dp(156, c0, kappa, 0.0, mu0, mu_d, v_cost, allow_restart=True)
            # 3. Optimal Luck switch ONLY (no restart)
            r_luck_opt = solve_3action_dp(156, c0, kappa, delta156, mu0, mu_d, v_cost, allow_restart=False)
            # 4. Joint Optimal {Restart, Fast, Slow}
            r_joint = solve_3action_dp(156, c0, kappa, delta156, mu0, mu_d, v_cost, allow_restart=True)
            key = f"c0={c0}_kappa={kappa}"
            results["cases"][key] = {
                "shipped_luck_mult": ship_mult,
                "softbound_only": r_sb_only,
                "opt_luck_no_restart": r_luck_opt,
                "joint_3action": r_joint,
            }
            print(
                f"  T=156 c0={c0:2d} kappa={kappa:4.2f}: "
                f"ShippedLuck={ship_mult:.2f}x | OptLuck(noRS)={r_luck_opt['mult_vs_full_net']:.2f}x | "
                f"SoftBoundOnly={r_sb_only['mult_vs_full_net']:.2f}x | "
                f"JOINT(SB+Luck)={r_joint['mult_vs_full_net']:.2f}x "
                f"(fast={r_joint['fast_locks']:.1f}, slow={r_joint['slow_locks']:.2f})"
            )
    with open(out_json, "w") as f:
        json.dump(results, f, indent=2)
    print(f"Saved 3-action DP results to {out_json}")
