#!/usr/bin/env python3
"""Statistical analysis for Strategy Fusion (Clairvoyance Bias) inside wide_v2_48_net
(pure Python stdlib, 10,000-resample bootstrap 95% CIs, 5-fold game-grouped OOF re-ranking)."""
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


def bootstrap_ci(n, stat_fn, n_boot=10000, seed=20261226):
    rng = random.Random(seed)
    stats = []
    for _ in range(n_boot):
        idx = [rng.randrange(n) for _ in range(n)]
        stats.append(stat_fn(idx))
    stats.sort()
    return stats[int(0.025 * n_boot)], stats[int(0.975 * n_boot)]


def corr_and_t(xs, ys):
    n = len(xs)
    mx, my = mean(xs), mean(ys)
    vx, vy = sample_var(xs), sample_var(ys)
    if vx < 1e-12 or vy < 1e-12:
        return 0.0, 0.0
    r = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / ((n - 1) * math.sqrt(vx * vy))
    t = r * math.sqrt((n - 2) / max(1e-12, 1.0 - r * r))
    return r, t


def analyze_horizon(recs, T):
    N = len(recs)
    K = len(recs[0][f"y{T}_m0"])
    # Delta Y = Y(m1) - Y(m0): positive means runner-up m1 ACTUALLY BEAT wide_v2's winner m0!
    dy = []
    sdy2 = []
    for r in recs:
        diffs = [b - a for a, b in zip(r[f"y{T}_m0"], r[f"y{T}_m1"])]
        dy.append(mean(diffs))
        sdy2.append(sample_var(diffs))

    seeds = sorted(set(r["seed"] for r in recs))
    s2f = {s: i % 5 for i, s in enumerate(seeds)}
    folds = [s2f[r["seed"]] for r in recs]

    ci_dy = bootstrap_ci(N, lambda idx: mean([dy[i] for i in idx]))
    print(f"\n================ STRATEGY FUSION AUDIT | T={T} LOCKS (N={N}, K={K}, games={len(seeds)}) ================")
    print(f"  Mean true rollout diff Y(m1) - Y(m0): {mean(dy):+.4f} [{ci_dy[0]:+.4f}, {ci_dy[1]:+.4f}] rows")
    print(f"  (Negative means m0 is truly better on average; positive individual points are m0 mistakes)")

    if T == 24:
        print("\n--- 1. Magnitude & Selection Bias (m0 vs m1 across 48 worlds) ---")
        for key in ["s_clair", "s_p7", "s_rigid", "p7_opt", "fusion_p7", "fusion_all", "world_std", "n_win_prefixes"]:
            v0 = [float(r["m0"][key]) for r in recs]
            v1 = [float(r["m1"][key]) for r in recs]
            diff = [a - b for a, b in zip(v0, v1)]
            ci_d = bootstrap_ci(N, lambda idx: mean([diff[i] for i in idx]))
            print(
                f"  {key:15s}: m0={mean(v0):.4f}  m1={mean(v1):.4f}  "
                f"diff(m0-m1)={mean(diff):+.4f} [{ci_d[0]:+.4f}, {ci_d[1]:+.4f}]"
            )

    print(f"\n--- 2. Predictive Signal for Runner-Up Upsets (Delta Y = Y(m1) - Y(m0)) ---")
    for name, fn in [
        ("d_s_clair (m1-m0)", lambda r: r["m1"]["s_clair"] - r["m0"]["s_clair"]),
        ("d_s_p7    (m1-m0)", lambda r: r["m1"]["s_p7"] - r["m0"]["s_p7"]),
        ("d_s_rigid (m1-m0)", lambda r: r["m1"]["s_rigid"] - r["m0"]["s_rigid"]),
        ("d_p7_opt  (m1-m0)", lambda r: r["m1"]["p7_opt"] - r["m0"]["p7_opt"]),
        ("d_fusion_p7(m1-m0)", lambda r: r["m1"]["fusion_p7"] - r["m0"]["fusion_p7"]),
        ("d_fusion_all(m1-m0)", lambda r: r["m1"]["fusion_all"] - r["m0"]["fusion_all"]),
        ("d_world_std(m1-m0)", lambda r: r["m1"]["world_std"] - r["m0"]["world_std"]),
        ("d_n_win_pref(m1-m0)", lambda r: float(r["m1"]["n_win_prefixes"] - r["m0"]["n_win_prefixes"])),
    ]:
        xs = [fn(r) for r in recs]
        r_val, t_val = corr_and_t(xs, dy)
        ci_r = bootstrap_ci(N, lambda idx: corr_and_t([xs[i] for i in idx], [dy[i] for i in idx])[0])
        print(f"  {name:20s}: r={r_val:+.4f} [{ci_r[0]:+.4f}, {ci_r[1]:+.4f}]  t={t_val:+.2f}")

    print(f"\n--- 3. Zero-Cost De-Fused Re-ranking (Direct & 5-fold Game-Grouped OOF) ---")
    for pen_name, pen_key in [("fusion_p7", "fusion_p7"), ("fusion_all", "fusion_all"), ("world_std", "world_std")]:
        # First check fixed lambda grid
        lambdas = [0.0, 0.25, 0.50, 0.75, 1.0, 1.5, 2.0]
        print(f"  Penalty = {pen_name}:")
        for lam in lambdas:
            flips = []
            gains = []
            for i, r in enumerate(recs):
                s0 = r["m0"]["s_clair"] - lam * r["m0"][pen_key]
                s1 = r["m1"]["s_clair"] - lam * r["m1"][pen_key]
                if s1 > s0:
                    flips.append(i)
                    gains.append(dy[i])
                else:
                    gains.append(0.0)
            ci_g = bootstrap_ci(N, lambda idx: mean([gains[i] for i in idx]))
            per_flip = mean([dy[i] for i in flips]) if flips else 0.0
            print(
                f"    lam={lam:4.2f}: flips={len(flips):3d}/{N} ({100*len(flips)/N:4.1f}%)  "
                f"net_gain={mean(gains):+.4f} [{ci_g[0]:+.4f}, {ci_g[1]:+.4f}] rows/dec  (per_flip={per_flip:+.4f})"
            )
        # 5-fold OOF selection of best lambda on train fold
        oof_gains = [0.0] * N
        oof_flips = 0
        chosen_lams = []
        for f in range(5):
            tr = [i for i in range(N) if folds[i] != f]
            te = [i for i in range(N) if folds[i] == f]
            best_l = 0.0
            best_tr = -1e9
            for lam in lambdas:
                g_tr = mean([
                    dy[i] if (recs[i]["m1"]["s_clair"] - lam * recs[i]["m1"][pen_key]) > (recs[i]["m0"]["s_clair"] - lam * recs[i]["m0"][pen_key]) else 0.0
                    for i in tr
                ])
                if g_tr > best_tr:
                    best_tr = g_tr
                    best_l = lam
            chosen_lams.append(best_l)
            for i in te:
                s0 = recs[i]["m0"]["s_clair"] - best_l * recs[i]["m0"][pen_key]
                s1 = recs[i]["m1"]["s_clair"] - best_l * recs[i]["m1"][pen_key]
                if s1 > s0:
                    oof_gains[i] = dy[i]
                    oof_flips += 1
        ci_oof = bootstrap_ci(N, lambda idx: mean([oof_gains[i] for i in idx]))
        print(
            f"    5-fold OOF (lams={chosen_lams}): flips={oof_flips}/{N}  "
            f"OOF_gain={mean(oof_gains):+.4f} [{ci_oof[0]:+.4f}, {ci_oof[1]:+.4f}] rows/dec"
        )


def main():
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("research/strategy_fusion/results/fusion_32.jsonl")
    recs = [json.loads(l) for l in path.open() if l.strip()]
    K = len(recs[0]["y24_m0"])
    d0 = sum(r["dead_m0"] for r in recs)
    d1 = sum(r["dead_m1"] for r in recs)
    print(f"Loaded {len(recs)} close competing wide_v2_48_net decisions from {path}")
    print(f"Overflow/dead rollouts: m0={d0}/{len(recs)*K} ({100*d0/(len(recs)*K):.3f}%), m1={d1}/{len(recs)*K} ({100*d1/(len(recs)*K):.3f}%)")
    analyze_horizon(recs, 24)
    analyze_horizon(recs, 16)


if __name__ == "__main__":
    main()
