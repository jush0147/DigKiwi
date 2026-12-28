#!/usr/bin/env python3
"""Pure-stdlib paired statistical analysis for selective_4pps 100L blind test."""
import csv
import math
import random
import sys


def stats(xs):
    n = len(xs)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1)) if n > 1 else 0.0
    return m, sd, min(xs), max(xs)


def paired_boot_perm(diffs, n_boot=20000, n_perm=20000, seed=12345):
    rng = random.Random(seed)
    n = len(diffs)
    obs = sum(diffs) / n
    se = math.sqrt(sum((d - obs) ** 2 for d in diffs) / (n * (n - 1))) if n > 1 else 0.0
    boots = []
    for _ in range(n_boot):
        s = sum(diffs[rng.randrange(n)] for _ in range(n))
        boots.append(s / n)
    boots.sort()
    lo = boots[int(0.025 * n_boot)]
    hi = boots[int(0.975 * n_boot)]
    ge = 0
    for _ in range(n_perm):
        s = sum(d if rng.random() < 0.5 else -d for d in diffs)
        if abs(s / n) >= abs(obs) - 1e-12:
            ge += 1
    p = (ge + 1) / (n_perm + 1)
    return obs, se, lo, hi, p


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "research/selective_4pps/blind_96.csv"
    rows = list(csv.DictReader(open(path)))
    n = len(rows)
    base_l = [int(r["base_locks"]) for r in rows]
    sel_l = [int(r["sel_locks"]) for r in rows]
    diffs = [s - b for s, b in zip(sel_l, base_l)]

    b_top = sum(int(r["base_topout"]) for r in rows)
    s_top = sum(int(r["sel_topout"]) for r in rows)
    b_o250 = sum(int(r["base_over250"]) for r in rows)
    s_o250 = sum(int(r["sel_over250"]) for r in rows)
    tot_b_locks = sum(base_l)
    tot_s_locks = sum(sel_l)
    tot_trig = sum(int(r["sel_triggers"]) for r in rows)
    tot_sw = sum(int(r["sel_switches"]) for r in rows)

    bm, bsd, bmin, bmax = stats(base_l)
    sm, ssd, smin, smax = stats(sel_l)
    obs, se, lo, hi, p = paired_boot_perm(diffs)
    wins = sum(1 for d in diffs if d < 0)
    ties = sum(1 for d in diffs if d == 0)
    losses = sum(1 for d in diffs if d > 0)

    b_ms = sum(float(r["base_mean_ms"]) * int(r["base_locks"]) for r in rows) / tot_b_locks
    s_ms = sum(float(r["sel_mean_ms"]) * int(r["sel_locks"]) for r in rows) / tot_s_locks
    b_max_ms = max(float(r["base_max_ms"]) for r in rows)
    s_max_ms = max(float(r["sel_max_ms"]) for r in rows)
    s_p95_med = sorted(float(r["sel_p95_ms"]) for r in rows)[n // 2]

    print(f"=== Paired 100L Blind Test (N = {n} pairs, {2*n} games) ===")
    print(f"fun_base: mean={bm:.3f} (sd={bsd:.2f}, min={bmin}, max={bmax}, <=175:{sum(x<=175 for x in base_l)}, <=170:{sum(x<=170 for x in base_l)})")
    print(f"          topouts={b_top}/{n}, mean_ms={b_ms:.2f}ms, max_ms={b_max_ms:.1f}ms, >250ms={b_o250}/{tot_b_locks} ({100*b_o250/tot_b_locks:.3f}%)")
    print(f"sel_v2  : mean={sm:.3f} (sd={ssd:.2f}, min={smin}, max={smax}, <=175:{sum(x<=175 for x in sel_l)}, <=170:{sum(x<=170 for x in sel_l)})")
    print(f"          topouts={s_top}/{n}, mean_ms={s_ms:.2f}ms, med_p95={s_p95_med:.1f}ms, max_ms={s_max_ms:.1f}ms, >250ms={s_o250}/{tot_s_locks} ({100*s_o250/tot_s_locks:.3f}%)")
    print(f"          triggers={tot_trig}/{tot_s_locks} ({100*tot_trig/tot_s_locks:.2f}%), switches={tot_sw}/{tot_s_locks} ({100*tot_sw/tot_s_locks:.2f}%, {100*tot_sw/max(1,tot_trig):.1f}% of triggers)")
    print(f"Paired diff (sel_v2 - fun_base): {obs:+.3f} ± {se:.3f} pieces, 95% CI [{lo:+.3f}, {hi:+.3f}], perm p = {p:.4f}")
    print(f"W/T/L (sel_v2 wins = fewer pieces): {wins}W / {ties}T / {losses}L")


if __name__ == "__main__":
    main()
