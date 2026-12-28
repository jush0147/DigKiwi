#!/usr/bin/env python3
"""Reproducible statistical analysis of research/prefix_prior/blind_96_all.csv (pure stdlib)."""

import csv
import math
import pathlib
import random

CSV_PATH = pathlib.Path(__file__).with_name("blind_96_all.csv")


def load_rows():
    lines = [l for l in CSV_PATH.read_text().splitlines() if l and not l.startswith("#")]
    return list(csv.DictReader(lines))


def main():
    rows = load_rows()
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
    sdiff = sorted(diffs)
    med = 0.5 * (sdiff[n // 2 - 1] + sdiff[n // 2]) if n % 2 == 0 else sdiff[n // 2]

    b_ms = sum(float(r["base_ms"]) for r in rows) / n
    p_ms = sum(float(r["p40_net_ms"]) for r in rows) / n
    b_o250 = sum(int(r["base_o250"]) for r in rows)
    p_o250 = sum(int(r["p40_net_o250"]) for r in rows)
    b_top = sum(int(r["base_top"]) for r in rows)
    p_top = sum(int(r["p40_net_top"]) for r in rows)

    print(f"=== Frozen 2-way Real-100L Blind Benchmark: base vs p40_net (N={n}, Shipped Engine) ===\n")
    print(
        f"  base   : mean={mb:.3f}, sd={sdb:.2f}, min={min(base)}, <=175:{sum(x<=175 for x in base)}, "
        f"<=170:{sum(x<=170 for x in base)}, ms={b_ms:.2f}, >250={b_o250}, top={b_top}"
    )
    print(
        f"  p40_net: mean={mp:.3f}, sd={sdp:.2f}, min={min(p40)}, <=175:{sum(x<=175 for x in p40)}, "
        f"<=170:{sum(x<=170 for x in p40)}, ms={p_ms:.2f} ({100*(p_ms/b_ms-1):+.1f}%), >250={p_o250}, top={p_top}"
    )
    print(
        f"\n  Paired diff (p40_net - base, N={n}): {dm:+.3f} +/- {dse:.3f} (t={t_stat:+.2f}) | "
        f"95% Bootstrap CI [{lo:+.2f}, {hi:+.2f}] | perm p={p_perm:.4f} | med={med:+.1f} | W/T/L={w}/{t}/{l}"
    )


if __name__ == "__main__":
    main()
