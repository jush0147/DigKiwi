#!/usr/bin/env python3
"""Paired bootstrap analysis for full-100L MeanPatient vs shipped V2 Wide 48 Net."""
import collections
import csv
import math
import random
import sys


def exp_tail_score(locks, theta):
    m = min(locks)
    return m - math.log(sum(math.exp(-theta * (x - m)) for x in locks) / len(locks)) / theta


def main():
    by_arm = collections.defaultdict(dict)
    for p in sys.argv[1:]:
        with open(p, newline="") as f:
            for r in csv.DictReader(f):
                by_arm[r["arm"]][int(r["seed"])] = {
                    "locks": int(r["locks"]),
                    "top_out": int(r["top_out"]),
                    "total_ms": float(r["total_ms"]),
                    "mean_ms": float(r["mean_ms"]),
                    "max_ms": float(r["max_ms"]),
                    "gv_strict": int(r["grav_viol_strict"]),
                    "gv_safe": int(r["grav_viol_safe"]),
                    "trig": int(r["mp_trig"]),
                    "sw": int(r["mp_sw"]),
                    "d25": int(r["locks_d25"]),
                    "d50": int(r["locks_d50"]),
                    "d75": int(r["locks_d75"]),
                }

    seeds = sorted(set(by_arm["shipped"].keys()) & set(by_arm["mp108_g25"].keys()))
    n = len(seeds)
    print(f"=== Full-100L Blind Test: mp108_g25 vs shipped (N={n} paired official 100L games) ===\n")

    for arm in ["shipped", "mp108_g25"]:
        rs = [by_arm[arm][s] for s in seeds]
        ls = [r["locks"] for r in rs]
        mu = sum(ls) / n
        sd = math.sqrt(sum((x - mu) ** 2 for x in ls) / (n - 1)) if n > 1 else 0.0
        tot_locks = sum(ls)
        tot_ms = sum(r["total_ms"] for r in rs)
        mx = max(r["max_ms"] for r in rs)
        gvs = sum(r["gv_strict"] for r in rs)
        gv_sf = sum(r["gv_safe"] for r in rs)
        tr = sum(r["trig"] for r in rs)
        sw = sum(r["sw"] for r in rs)
        to = sum(r["top_out"] for r in rs)
        print(
            f"{arm:10s}: Mean={mu:6.2f} SD={sd:5.2f} Min={min(ls):3d} <=175:{sum(x<=175 for x in ls):2d} "
            f"<=170:{sum(x<=170 for x in ls):2d} TopOut={to}  ms/lock={tot_ms/tot_locks:5.1f} "
            f"max_ms={mx:6.1f} gv_strict={gvs} gv_safe={gv_sf} trig={tr}/{tot_locks} ({100*tr/tot_locks:.1f}%) "
            f"sw={sw}/{max(tr,1)} ({100*sw/max(tr,1):.1f}%)"
        )

    b_l = [by_arm["shipped"][s]["locks"] for s in seeds]
    m_l = [by_arm["mp108_g25"][s]["locks"] for s in seeds]
    diffs = [m_l[i] - b_l[i] for i in range(n)]
    mu_d = sum(diffs) / n
    se_d = math.sqrt(sum((d - mu_d) ** 2 for d in diffs) / (n * (n - 1))) if n > 1 else 0.0
    w = sum(1 for d in diffs if d < 0)
    l = sum(1 for d in diffs if d > 0)
    t = sum(1 for d in diffs if d == 0)

    rng = random.Random(20261230)
    b_mu, b_t25, b_t40 = [], [], []
    for _ in range(10000):
        idx = [rng.randrange(n) for _ in range(n)]
        sb = [b_l[i] for i in idx]
        sm = [m_l[i] for i in idx]
        b_mu.append((sum(sm) - sum(sb)) / n)
        b_t25.append(exp_tail_score(sm, 0.25) - exp_tail_score(sb, 0.25))
        b_t40.append(exp_tail_score(sm, 0.40) - exp_tail_score(sb, 0.40))
    b_mu.sort()
    b_t25.sort()
    b_t40.sort()
    p_ge = sum(1 for x in b_mu if x >= 0.0) / len(b_mu)
    dt25 = exp_tail_score(m_l, 0.25) - exp_tail_score(b_l, 0.25)
    dt40 = exp_tail_score(m_l, 0.40) - exp_tail_score(b_l, 0.40)
    print(f"\nPaired ΔMean (mp108_g25 - shipped): {mu_d:+.3f} ± {se_d:.3f} locks  95% CI [{b_mu[250]:+.3f}, {b_mu[9750]:+.3f}]  p(>=0)={p_ge:.4f}")
    print(f"W/L/T: {w}W / {l}L / {t}T  (transfer vs #332 -1.25 pred: {100*(-mu_d)/1.25:.1f}%)")
    print(f"ΔTail(θ=0.25): {dt25:+.3f} [{b_t25[250]:+.3f}, {b_t25[9750]:+.3f}]")
    print(f"ΔTail(θ=0.40): {dt40:+.3f} [{b_t40[250]:+.3f}, {b_t40[9750]:+.3f}]")

    # Mid-game checkpoint progression
    for cp in ["d25", "d50", "d75"]:
        cd = [by_arm["mp108_g25"][s][cp] - by_arm["shipped"][s][cp] for s in seeds]
        print(f"  Checkpoint {cp}: Δ={sum(cd)/n:+.3f} locks")


if __name__ == "__main__":
    main()
