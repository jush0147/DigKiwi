#!/usr/bin/env python3
"""Reproducible analysis of research/lse_tilt/blind_96_all.csv (pure stdlib)."""

import csv
import math
import pathlib
import random

CSV_PATH = pathlib.Path(__file__).with_name("blind_96_all.csv")
VARIANTS = ["fun_base", "fun_T10", "fun_T167"]


def load_rows():
    lines = [l for l in CSV_PATH.read_text().splitlines() if l and not l.startswith("#")]
    return list(csv.DictReader(lines))


def mean_sd(xs):
    n = len(xs)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return m, sd


def paired_stats(a, b, n_boot=10000, n_perm=10000, seed=42):
    diffs = [x - y for x, y in zip(a, b)]
    n = len(diffs)
    m = sum(diffs) / n
    se = math.sqrt(sum((d - m) ** 2 for d in diffs) / (n - 1) / n)
    rng = random.Random(seed)
    boots = sorted(sum(diffs[rng.randrange(n)] for _ in range(n)) / n for _ in range(n_boot))
    lo, hi = boots[int(0.025 * n_boot)], boots[int(0.975 * n_boot)]
    obs = abs(m)
    ge = sum(
        abs(sum(d if rng.getrandbits(1) else -d for d in diffs) / n) >= obs - 1e-12
        for _ in range(n_perm)
    )
    p = (ge + 1) / (n_perm + 1)
    w = sum(d < 0 for d in diffs)
    t = sum(d == 0 for d in diffs)
    l = sum(d > 0 for d in diffs)
    # SD difference paired bootstrap
    _, sda = mean_sd(a)
    _, sdb = mean_sd(b)
    sd_diff = sda - sdb
    sd_boots = []
    for _ in range(4000):
        idx = [rng.randrange(n) for _ in range(n)]
        _, sa = mean_sd([a[i] for i in idx])
        _, sb = mean_sd([b[i] for i in idx])
        sd_boots.append(sa - sb)
    sd_boots.sort()
    sd_lo, sd_hi = sd_boots[100], sd_boots[3900]
    return m, se, lo, hi, p, w, t, l, sd_diff, sd_lo, sd_hi


def exp_ratio_ci(a, b, theta, n_boot=4000, seed=123):
    """Empirical ratio E[exp(-theta * a)] / E[exp(-theta * b)] with paired bootstrap 95% CI."""
    n = len(a)
    shift = min(min(a), min(b))
    ea = [math.exp(-theta * (x - shift)) for x in a]
    eb = [math.exp(-theta * (x - shift)) for x in b]
    ratio = sum(ea) / sum(eb)
    rng = random.Random(seed)
    boots = []
    for _ in range(n_boot):
        sa = 0.0
        sb = 0.0
        for _ in range(n):
            i = rng.randrange(n)
            sa += ea[i]
            sb += eb[i]
        boots.append(sa / sb)
    boots.sort()
    return ratio, boots[100], boots[3900]


def main():
    rows = load_rows()
    n = len(rows)
    data = {v: [int(r[f"{v}_p"]) for r in rows] for v in VARIANTS}
    print(f"=== Frozen 3-way Real-100L LSE Risk-Tilting Benchmark (N={n}, Shipped Engine) ===\n")
    print(
        f"{'Variant':10s} | {'Comp':>5s} | {'Mean':>7s} | {'SD':>5s} | {'Min':>3s} | "
        f"{'p10':>5s} | {'<=175':>5s} | {'<=172':>5s} | {'<=170':>5s} | {'ms':>5s} | {'>250':>4s}"
    )
    print("-" * 82)
    for v in VARIANTS:
        xs = data[v]
        m, sd = mean_sd(xs)
        sxs = sorted(xs)
        p10 = sxs[int(0.10 * (n - 1))]
        ms = sum(float(r[f"{v}_ms"]) for r in rows) / n
        o250 = sum(int(r[f"{v}_o250"]) for r in rows)
        comp = sum(int(r[f"{v}_top"]) == 0 for r in rows)
        print(
            f"{v:10s} | {comp:2d}/{n:2d} | {m:7.3f} | {sd:5.2f} | {min(xs):3d} | "
            f"{p10:5.1f} | {sum(x<=175 for x in xs):5d} | {sum(x<=172 for x in xs):5d} | "
            f"{sum(x<=170 for x in xs):5d} | {ms:5.1f} | {o250:4d}"
        )

    print("\n=== Paired Comparison vs fun_base (N=96) ===")
    for v in VARIANTS[1:]:
        m, se, lo, hi, p, w, t, l, sdd, sdlo, sdhi = paired_stats(data[v], data["fun_base"])
        print(
            f"  {v:8s}: diff={m:+.3f} +/- {se:.3f} [{lo:+.2f}, {hi:+.2f}] (perm p={p:.4f}) | "
            f"W/T/L={w}/{t}/{l} | SD diff={sdd:+.2f} [{sdlo:+.2f}, {sdhi:+.2f}]"
        )

    print("\n=== Empirical Exponential God-Run Ratio E[exp(-theta*P)] / E[exp(-theta*P_base)] ===")
    for theta in (0.25, 0.50, 0.80, 1.07):
        parts = []
        for v in VARIANTS[1:]:
            r, lo, hi = exp_ratio_ci(data[v], data["fun_base"], theta)
            parts.append(f"{v}={r:.2f}x [{lo:.2f}, {hi:.2f}]")
        print(f"  theta={theta:.2f}: " + " | ".join(parts))


if __name__ == "__main__":
    main()
