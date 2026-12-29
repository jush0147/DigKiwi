#!/usr/bin/env python3
"""
Exact 10s console rate-limited Renewal-Reward DP:
  attempt_time = max(t_min_sec, c0_sec + fast_locks/pps + kappa*slow_locks/pps)
Solves both 2-action Soft-Bound and 3-action Joint {Restart, Net, Luck} under
the Windows console default (6 starts/min -> t_min = 10s, c0 = 2s, 4 PPS).
"""
import json
import math
import sys

from solve_dp import make_kernel, normal_cdf


def solve_rate_limited(
    target,
    mu0,
    mu_d,
    v_cost,
    t_min_sec=10.0,
    c0_sec=2.0,
    pps=4.0,
    kappa=3.54,
    delta=0.0,
    allow_restart=True,
    d_max_luck=82,
    dx=0.2,
    x_min=144.0,
    x_max=208.0,
):
    floor_eq = t_min_sec * pps
    c0_eq = c0_sec * pps
    free_eq = max(0.0, floor_eq - c0_eq)
    cum = 0.0
    d_free = 0
    for d in range(100):
        if cum + mu_d[d] <= free_eq:
            cum += mu_d[d]
            d_free = d + 1
        else:
            break
    step_cost = [0.0 if d < d_free else mu_d[d] for d in range(100)]
    if d_free < 100:
        step_cost[d_free] = max(0.0, cum + mu_d[d_free] - free_eq)

    n_grid = int(round((x_max - x_min) / dx)) + 1
    xs = [x_min + i * dx for i in range(n_grid)]
    i0 = max(0, min(n_grid - 1, int(round((mu0 - x_min) / dx))))
    kf_all = [make_kernel(v_cost[d] - v_cost[d + 1], dx) for d in range(100)]

    def mk_s(dv, sh):
        sd = math.sqrt(max(dv, 1e-6))
        half = max(1, int(math.ceil((3.8 * sd + abs(sh)) / dx)))
        ks = list(range(-half, half + 1))
        ws = [math.exp(-0.5 * ((k * dx - sh) / sd) ** 2) for k in ks]
        s = sum(ws)
        return [(k, w / s) for k, w in zip(ks, ws)]

    ks_all = [mk_s(v_cost[d] - v_cost[d + 1], -delta) for d in range(100)]
    p_full = normal_cdf((target + 0.5 - mu0) / math.sqrt(v_cost[0]))
    lam_full = p_full / max(floor_eq, c0_eq + mu0)

    def eval_lam(lam):
        U = [1.0 if x <= target + 0.5 else 0.0 for x in xs]
        acts = [[1] * n_grid for _ in range(100)]
        for d in range(99, -1, -1):
            kf, ks = kf_all[d], ks_all[d]
            cf = lam * step_cost[d]
            cs = lam * (step_cost[d] + (kappa - 1.0) * mu_d[d])
            can_slow = (delta > 0.0) and (d <= d_max_luck)
            can_stop = allow_restart and (d >= d_free)
            U_new = [0.0] * n_grid
            ad = acts[d]
            for i in range(n_grid):
                ef = 0.0
                for k, w in kf:
                    j = min(n_grid - 1, max(0, i + k))
                    ef += w * U[j]
                qf = ef - cf
                qs = -1e9
                if can_slow:
                    es = 0.0
                    for k, w in ks:
                        j = min(n_grid - 1, max(0, i + k))
                        es += w * U[j]
                    qs = es - cs
                if can_stop:
                    best, a = 0.0, 0
                    if qf > best:
                        best, a = qf, 1
                    if qs > best:
                        best, a = qs, 2
                    U_new[i], ad[i] = best, a
                else:
                    if qs > qf:
                        U_new[i], ad[i] = qs, 2
                    else:
                        U_new[i], ad[i] = qf, 1
            U = U_new
        return U[i0] - lam * floor_eq, acts

    lo, hi = lam_full * 0.5, max(lam_full * 20.0, 1e-12)
    while eval_lam(hi)[0] > 0.0:
        hi *= 2.0
    for _ in range(28):
        mid = 0.5 * (lo + hi)
        if eval_lam(mid)[0] > 0.0:
            lo = mid
        else:
            hi = mid
    lam_star = 0.5 * (lo + hi)
    _, acts = eval_lam(lam_star)

    P = [0.0] * n_grid
    P[i0] = 1.0
    tot_cost_eq = floor_eq
    fast_l, slow_l = 0.0, 0.0
    for d in range(100):
        P_next = [0.0] * n_grid
        kf, ks, ad = kf_all[d], ks_all[d], acts[d]
        for i, pi in enumerate(P):
            if pi == 0.0:
                continue
            a = ad[i]
            if a == 0:
                continue
            elif a == 1:
                fast_l += pi * mu_d[d]
                tot_cost_eq += pi * step_cost[d]
                kern = kf
            else:
                slow_l += pi * mu_d[d]
                tot_cost_eq += pi * (step_cost[d] + (kappa - 1.0) * mu_d[d])
                kern = ks
            for k, w in kern:
                j = min(n_grid - 1, max(0, i + k))
                P_next[j] += pi * w
        P = P_next
    p_hit = sum(P[i] for i in range(n_grid) if xs[i] <= target + 0.5)
    lam_chk = p_hit / tot_cost_eq
    return {
        "d_free": d_free,
        "ret": p_hit / p_full,
        "eff_sec": tot_cost_eq / pps,
        "fast_l": fast_l,
        "slow_l": slow_l,
        "mult_vs_full": lam_chk / lam_full,
    }


if __name__ == "__main__":
    data = json.load(open("research/optimal_stopping/frozen_dp_64.json"))
    cal = data["calibration"]
    mu0, mu_d, v_cost = cal["mu0"], cal["mu_d"], cal["v_cost"]
    jdata = json.load(open("research/optimal_stopping/joint_luck_results.json"))
    delta156 = jdata["delta156"]

    det_tau = {170: 146.0, 165: 133.23, 161: 120.34, 156: 107.72}
    full_sec = 2.0 + mu0 / 4.0
    print("=== EXACT 10s RATE-LIMITED DP (max(10s, 2s + locks/4), 4 PPS) ===")
    for T in [170, 165, 161, 156]:
        r = solve_rate_limited(T, mu0, mu_d, v_cost, 10.0, 2.0, 4.0, 3.54, 0.0, True)
        det_sec = max(10.0, 2.0 + det_tau[T] / 4.0)
        mult_vs_det = r["mult_vs_full"] * (det_sec / full_sec)
        print(
            f"  T={T} SoftBoundOnly (d_free={r['d_free']}): ret={100*r['ret']:.1f}%, "
            f"eff={r['eff_sec']:.2f}s (full={full_sec:.1f}s, det={det_sec:.1f}s) "
            f"=> vsFull={r['mult_vs_full']:.2f}x, vsDetBound={mult_vs_det:.2f}x"
        )

    r_luck = solve_rate_limited(156, mu0, mu_d, v_cost, 10.0, 2.0, 4.0, 3.54, delta156, False)
    r_joint = solve_rate_limited(156, mu0, mu_d, v_cost, 10.0, 2.0, 4.0, 3.54, delta156, True)
    det156_sec = 2.0 + det_tau[156] / 4.0
    print(
        f"  T=156 OptLuck(noRS, 10s): vsFull={r_luck['mult_vs_full']:.2f}x, "
        f"eff={r_luck['eff_sec']:.2f}s, slow={r_luck['slow_l']:.2f}"
    )
    print(
        f"  T=156 JOINT(SB+Luck, 10s): vsFull={r_joint['mult_vs_full']:.2f}x, "
        f"vsDetBound={r_joint['mult_vs_full']*(det156_sec/full_sec):.2f}x, "
        f"eff={r_joint['eff_sec']:.2f}s, fast={r_joint['fast_l']:.1f}, slow={r_joint['slow_l']:.2f}"
    )
