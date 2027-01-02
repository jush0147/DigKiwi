#!/usr/bin/env python3
"""Analyze unbiased Guided SMC rare-tail results (tail_cheap_luck) across groups.
Resamples whole groups (20,000 bootstrap draws) for 95% CIs on P(<=k) and arm ratios.
Pure Python stdlib (no external dependencies)."""
import math
import random
import statistics
import sys


def read_groups(files):
    groups = {}
    for path in files:
        with open(path) as f:
            for line in f:
                v = line.strip().split(",")
                if len(v) < 13 or v[0] == "seed":
                    continue
                groups.setdefault(v[0], {})[v[1]] = v
    return groups


def main():
    target = 165
    files = []
    for a in sys.argv[1:]:
        if a.startswith("target="):
            target = int(a.split("=", 1)[1])
        else:
            files.append(a)
    G = read_groups(files)
    arms = []
    for g in G.values():
        for k in g:
            if k != "start" and k not in arms:
                arms.append(k)
    keep = [
        g
        for g in G.values()
        if "start" in g and (float(g["start"][11]) == 0.0 or all(a in g for a in arms))
    ]
    n = len(keep)
    print(f"Complete groups: {n} / {len(G)} (target={target}, arms={arms})")
    if n == 0:
        return
    avg_lock = statistics.mean(float(g["start"][12]) for g in keep if float(g["start"][11]) > 0)
    avg_dug = statistics.mean(float(g["start"][13]) for g in keep if float(g["start"][11]) > 0)
    start_w = statistics.mean(float(g["start"][11]) for g in keep)
    start_s = sum(float(g["start"][6]) for g in keep)
    print(f"  start: reach_line={start_w:.4e}, avg_lock={avg_lock:.1f}, avg_dug={avg_dug:.1f}, total_wall={start_s:.0f}s")

    P = {a: [] for a in arms}
    for a in arms:
        wall = sum(float(g[a][6]) for g in keep if a in g)
        locks = sum(int(g[a][9]) for g in keep if a in g)
        eff = statistics.mean(float(g[a][3]) for g in keep if a in g)
        noise = statistics.mean(float(g[a][10]) for g in keep if a in g)
        sec_per_lock = statistics.mean(float(g[a][7]) for g in keep if a in g)
        sw, calls, plays = 0, 0, 0
        for g in keep:
            if a in g and "/" in g[a][8]:
                s, c, p = (int(x) for x in g[a][8].split("/"))
                sw += s
                calls += c
                plays += p
        sw_pct = f"{100.0 * sw / calls:.1f}%" if calls else "0.0%"
        pl_avg = f"{plays / calls:.1f}" if calls else "0.0"
        print(
            f"  {a:18s}: wall={wall:6.0f}s ({sec_per_lock:.3f}s/lock 1t), locks={locks:6d}, "
            f"eff_roots={eff:4.1f}, noise={noise:5.0f}, switch={sw_pct} ({sw}/{calls}), plays/call={pl_avg}"
        )
        for g in keep:
            if a in g:
                P[a].append([float(x) for x in g[a][11:]])
            else:
                P[a].append([0.0] * 13)

    rng = random.Random(1)
    n_boot = 20000
    boots = [[rng.randrange(n) for _ in range(n)] for _ in range(n_boot)]

    print("\nUnbiased P(locks <= k) and Paired Ratios [95% group bootstrap CI]:")
    lo_t = target - 12
    for idx in range(12, -1, -1):
        k = lo_t + idx
        pos = {a: sum(1 for row in P[a] if row[idx] > 0.0) for a in arms}
        if max(pos.values()) < 3:
            break
        parts = []
        boot_means = {}
        for a in arms:
            col = [row[idx] for row in P[a]]
            mu = sum(col) / n
            bvals = [sum(col[i] for i in b) / n for b in boots]
            boot_means[a] = bvals
            sd = statistics.stdev(bvals) if mu > 0 else 0.0
            rel = 100.0 * sd / mu if mu > 0 else 0.0
            parts.append(f"{a} {mu:.3e} (±{rel:.0f}%, {pos[a]}/{n})")
        base = arms[0]
        base_mu = sum(row[idx] for row in P[base]) / n
        for a in arms[1:]:
            mu = sum(row[idx] for row in P[a]) / n
            ratio = mu / base_mu if base_mu > 0 else float("nan")
            qs = sorted(
                boot_means[a][t] / max(boot_means[base][t], 1e-300) for t in range(n_boot)
            )
            lo, hi = qs[int(0.025 * n_boot)], qs[int(0.975 * n_boot)]
            parts.append(f"{a}/{base} = {ratio:.3f}× [{lo:.3f}, {hi:.3f}]")
        if len(arms) >= 3:
            a1, a2 = arms[1], arms[2]
            m1 = sum(row[idx] for row in P[a1]) / n
            m2 = sum(row[idx] for row in P[a2]) / n
            ratio = m1 / m2 if m2 > 0 else float("nan")
            qs = sorted(
                boot_means[a1][t] / max(boot_means[a2][t], 1e-300) for t in range(n_boot)
            )
            lo, hi = qs[int(0.025 * n_boot)], qs[int(0.975 * n_boot)]
            parts.append(f"{a1}/{a2} = {ratio:.3f}× [{lo:.3f}, {hi:.3f}]")
        print(f"  <= {k}: " + " | ".join(parts))


if __name__ == "__main__":
    main()
