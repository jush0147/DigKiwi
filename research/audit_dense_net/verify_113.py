#!/usr/bin/env python3
"""Independent pure-Python audit of Opus #113 (58e545d0) 3,000-game paired blind CSVs.
Verifies: seed uniqueness, zero overlap with dev/small seeds, exact raw means/SDs/tails/CPU,
paired differences, cross-fitted 2x2 OLS luck-removed differences, and bootstrap CIs."""
import json
import math
import random
import subprocess
from pathlib import Path


def git_show(commit, path):
    return subprocess.check_output(["git", "show", f"{commit}:{path}"], text=True)


def git_ls(commit, prefix):
    out = subprocess.check_output(
        ["git", "ls-tree", "-r", "--name-only", commit, prefix], text=True
    )
    return [l.strip() for l in out.splitlines() if l.strip()]


def solve_2x2_ols(X, y):
    # X is list of (x0, x1), y is list of float -> exact normal equations (X^T X) w = X^T y
    a00 = sum(r[0] * r[0] for r in X)
    a01 = sum(r[0] * r[1] for r in X)
    a11 = sum(r[1] * r[1] for r in X)
    b0 = sum(r[0] * yi for r, yi in zip(X, y))
    b1 = sum(r[1] * yi for r, yi in zip(X, y))
    det = a00 * a11 - a01 * a01
    return ((a11 * b0 - a01 * b1) / det, (-a01 * b0 + a00 * b1) / det)


def boot_ci(vals, n_boot=10000, seed=20261224):
    rng = random.Random(seed)
    n = len(vals)
    means = []
    for _ in range(n_boot):
        s = 0.0
        for _ in range(n):
            s += vals[rng.randrange(n)]
        means.append(s / n)
    means.sort()
    return means[int(0.025 * n_boot)], means[int(0.975 * n_boot)]


def main():
    commit = "58e545d017ec65533239d9bc12132cfe8214eff7"
    seeds = [l.strip() for l in git_show(commit, "research/dense_leaf/seeds.txt").splitlines() if l.strip()]
    assert len(seeds) == 3000, f"expected 3000 seeds, got {len(seeds)}"
    assert len(set(seeds)) == 3000, "duplicate seeds!"
    seed_ints = [int(s) for s in seeds]
    small_overlap = sum(1 for s in seed_ints if s <= 100000)
    print(f"Seeds verified: 3000 unique, <=100000 overlap: {small_overlap}")

    files = git_ls(commit, "research/dense_leaf/results")
    arms = ("plain", "narrow", "dense")
    data = {k: {} for k in arms}
    for k in arms:
        kfiles = sorted(f for f in files if f.startswith(f"research/dense_leaf/results/{k}-") and f.endswith(".csv"))
        total_rows = 0
        for f in kfiles:
            for line in git_show(commit, f).splitlines():
                if not line.strip():
                    continue
                parts = line.strip().split(",")
                assert len(parts) == 16, f"bad cols in {f}: {len(parts)}"
                data[k][parts[0]] = [float(x) for x in parts[1:]]
                total_rows += 1
        assert total_rows == 3000 and set(data[k].keys()) == set(seeds), f"{k} mismatch"

    summary = {"commit": commit, "n_seeds": 3000, "arms": {}, "comparisons": {}}
    for k in arms:
        rows = [data[k][s] for s in seeds]
        pcs = [r[0] for r in rows]
        topouts = sum(1 for p in pcs if p >= 999)
        assert topouts == 0
        mean = sum(pcs) / 3000.0
        sd = math.sqrt(sum((p - mean) ** 2 for p in pcs) / 2999.0)
        cpu_per_lk = sum(r[1] for r in rows) / sum(pcs)
        summary["arms"][k] = {
            "games": 3000,
            "topouts": topouts,
            "mean": round(mean, 4),
            "sd": round(sd, 4),
            "best": int(min(pcs)),
            "le_165": sum(1 for p in pcs if p <= 165),
            "le_170": sum(1 for p in pcs if p <= 170),
            "le_175": sum(1 for p in pcs if p <= 175),
            "cpu_per_lock_s": round(cpu_per_lk, 4),
        }

    # Exact cross-fitted 2-feature OLS luck removal matching Opus's split-half protocol
    z = {
        k: [(sum(data[k][s][3::2]), sum(data[k][s][4::2])) for s in seeds]
        for k in arms
    }
    fair = {k: [0.0] * 3000 for k in arms}
    for h in (0, 1):
        X, y = [], []
        for k in arms:
            idxs = [i for i in range(3000) if (i % 2) != h]
            mz0 = sum(z[k][i][0] for i in idxs) / len(idxs)
            mz1 = sum(z[k][i][1] for i in idxs) / len(idxs)
            my = sum(data[k][seeds[i]][0] for i in idxs) / len(idxs)
            for i in idxs:
                X.append((z[k][i][0] - mz0, z[k][i][1] - mz1))
                y.append(data[k][seeds[i]][0] - my)
        w0, w1 = solve_2x2_ols(X, y)
        for k in arms:
            for i in range(3000):
                if (i % 2) == h:
                    fair[k][i] = data[k][seeds[i]][0] - (z[k][i][0] * w0 + z[k][i][1] * w1)

    for a, b in (("dense", "narrow"), ("dense", "plain"), ("narrow", "plain")):
        raw = [data[a][s][0] - data[b][s][0] for s in seeds]
        adj = [fair[a][i] - fair[b][i] for i in range(3000)]
        r_m = sum(raw) / 3000.0
        a_m = sum(adj) / 3000.0
        r_sd = math.sqrt(sum((x - r_m) ** 2 for x in raw) / 2999.0)
        a_sd = math.sqrt(sum((x - a_m) ** 2 for x in adj) / 2999.0)
        r_ci = boot_ci(raw)
        a_ci = boot_ci(adj)
        summary["comparisons"][f"{a}_minus_{b}"] = {
            "raw_mean": round(r_m, 4),
            "raw_sd": round(r_sd, 4),
            "raw_ci95": [round(r_ci[0], 4), round(r_ci[1], 4)],
            "luck_removed_mean": round(a_m, 4),
            "luck_removed_sd": round(a_sd, 4),
            "luck_removed_ci95": [round(a_ci[0], 4), round(a_ci[1], 4)],
        }

    out_path = Path(__file__).resolve().parent / "verify_113_summary.json"
    out_path.write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
