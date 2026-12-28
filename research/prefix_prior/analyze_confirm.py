#!/usr/bin/env python3
"""Reproducible analysis of independent N=96 confirmation & pooled N=192 for p40_net (pure stdlib)."""

import csv
import math
import pathlib
import random

DIR = pathlib.Path(__file__).parent


def load_csv(path):
    lines = [l for l in path.read_text().splitlines() if l and not l.startswith("#")]
    return list(csv.DictReader(lines))


def report(rows, label):
    n = len(rows)
    base = [int(r["base_p"]) for r in rows]
    p40 = [int(r["p40_net_p"]) for r in rows]
    diffs = [a - b for a, b in zip(p40, base)]

    mb = sum(base) / n
    mp = sum(p40) / n
    sdb = math.sqrt(sum((x - mb) ** 2 for x in base) / (n - 1))
    sdp = math.sqrt(sum((x - mp) ** 2 for x in p40) / (n - 1))
    dm = sum(diffs) / n
    dse = math.sqrt(sum((d - dm) ** 2 for d in diffs) / (n - 1) / n)
    t_stat = dm / dse

    rng = random.Random(42)
    n_boot = 10000
    boots = sorted(sum(diffs[rng.randrange(n)] for _ in range(n)) / n for _ in range(n_boot))
    lo, hi = boots[int(0.025 * n_boot)], boots[int(0.975 * n_boot)]
    obs = abs(dm)
    n_perm = 20000
    ge = sum(
        abs(sum(d if rng.getrandbits(1) else -d for d in diffs) / n) >= obs - 1e-12
        for _ in range(n_perm)
    )
    p_perm = (ge + 1) / (n_perm + 1)
    w = sum(d < 0 for d in diffs)
    t = sum(d == 0 for d in diffs)
    l = sum(d > 0 for d in diffs)
    b_ms = sum(float(r["base_ms"]) for r in rows) / n
    p_ms = sum(float(r["p40_net_ms"]) for r in rows) / n
    o250 = sum(int(r["base_o250"]) + int(r["p40_net_o250"]) for r in rows)
    tops = sum(int(r["base_top"]) + int(r["p40_net_top"]) for r in rows)

    print(f"=== {label} (N={n}, >250ms={o250}, topouts={tops}) ===")
    print(
        f"  base   : mean={mb:.3f} (sd={sdb:.2f}), min={min(base)}, <=175:{sum(x<=175 for x in base)}, "
        f"<=170:{sum(x<=170 for x in base)}, ms={b_ms:.2f}"
    )
    print(
        f"  p40_net: mean={mp:.3f} (sd={sdp:.2f}), min={min(p40)}, <=175:{sum(x<=175 for x in p40)}, "
        f"<=170:{sum(x<=170 for x in p40)}, ms={p_ms:.2f} ({100*(p_ms/b_ms-1):+.1f}%)"
    )
    print(
        f"  Paired diff: {dm:+.3f} +/- {dse:.3f} (t={t_stat:+.2f}) | 95%CI [{lo:+.2f}, {hi:+.2f}] | "
        f"perm p={p_perm:.4f} | W/T/L={w}/{t}/{l}\n"
    )


def main():
    i96 = load_csv(DIR / "blind_96_all.csv")
    c96 = load_csv(DIR / "confirm_96_all.csv")
    report(c96, "Independent Pre-Registered Confirmation")
    report(i96, "Initial #283 Blind Benchmark")
    report(i96 + c96, "Pooled Total (Initial 96 + Confirmation 96)")


if __name__ == "__main__":
    main()
