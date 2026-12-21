#!/usr/bin/env python3
"""Independent verification of Astra 2 #73 trial.csv against issue #73 claims (Neon)."""
import csv
import math
import statistics
from collections import defaultdict

CSV_PATH = "/tmp/astra2_beam_transfer/research/beam_transfer/trial.csv"

rows = list(csv.DictReader(open(CSV_PATH, newline="")))
by_arm = defaultdict(dict)
for r in rows:
    by_arm[r["arm"]][int(r["seed"])] = r

seeds = sorted(by_arm["C"].keys())
assert len(rows) == 2940 and len(seeds) == 420
w56_arms = ["C", "L", "P", "R", "J", "T"]
for arm in w56_arms:
    mis = sum(1 for s in seeds if int(by_arm[arm][s]["n"]) != int(by_arm["C"][s]["n"]) or int(by_arm[arm][s]["same"]) != 1)
    assert mis == 0, f"Mismatch on {arm}: {mis}"
total_locks = sum(int(by_arm["C"][s]["n"]) for s in seeds)
le161 = {arm: sum(1 for s in seeds if int(by_arm[arm][s]["n"]) <= 161) for arm in sorted(by_arm)}
print(f"Verified 2,940 rows (420 seeds x 7 arms), all 6 width-56 arms exact-match on {total_locks} locks; <=161: {le161}")

def paired_ci(a, b, field, scale=1.0):
    diffs = [(float(by_arm[a][s][field]) - float(by_arm[b][s][field])) * scale for s in seeds]
    m = statistics.mean(diffs)
    se = statistics.stdev(diffs) / math.sqrt(len(diffs))
    lo, hi = m - 1.95996398454 * se, m + 1.95996398454 * se
    w = sum(1 for d in diffs if d < 0)
    t = sum(1 for d in diffs if d == 0)
    l = sum(1 for d in diffs if d > 0)
    return m, (lo, hi), (w, t, l)

for arm in ["C", "L", "P", "R", "J", "T", "U"]:
    cpu_ms = statistics.mean(float(by_arm[arm][s]["ns"]) / 1e6 for s in seeds)
    ecpu_ms = statistics.mean(float(by_arm[arm][s]["ens"]) / 1e6 for s in seeds)
    pcs = statistics.mean(float(by_arm[arm][s]["n"]) for s in seeds)
    print(f"  {arm}: mean_cpu={cpu_ms:.2f} ms, refill_cpu={ecpu_ms:.2f} ms, mean_locks={pcs:.3f}")

for label, a, b, field, sc in [
    ("T - C (cpu_ms)       ", "T", "C", "ns", 1e-6),
    ("T - J (cpu_ms)       ", "T", "J", "ns", 1e-6),
    ("T - L (cpu_ms)       ", "T", "L", "ns", 1e-6),
    ("T - C (refill cpu_ms)", "T", "C", "ens", 1e-6),
    ("U - C (locks)        ", "U", "C", "n", 1.0),
    ("U - C (cpu_ms)       ", "U", "C", "ns", 1e-6),
]:
    m, (lo, hi), wtl = paired_ci(a, b, field, sc)
    print(f"  {label}: {m:+.3f} [{lo:+.3f}, {hi:+.3f}] W/T/L={wtl}")

t_c_pct = 100.0 * (statistics.mean(float(by_arm["T"][s]["ns"]) for s in seeds) - statistics.mean(float(by_arm["C"][s]["ns"]) for s in seeds)) / statistics.mean(float(by_arm["C"][s]["ns"]) for s in seeds)
t_l_pct = 100.0 * (statistics.mean(float(by_arm["T"][s]["ns"]) for s in seeds) - statistics.mean(float(by_arm["L"][s]["ns"]) for s in seeds)) / statistics.mean(float(by_arm["L"][s]["ns"]) for s in seeds)
t_c_epct = 100.0 * (statistics.mean(float(by_arm["T"][s]["ens"]) for s in seeds) - statistics.mean(float(by_arm["C"][s]["ens"]) for s in seeds)) / statistics.mean(float(by_arm["C"][s]["ens"]) for s in seeds)
print(f"  Relative CPU: T vs C = {t_c_pct:+.1f}%, T vs L = {t_l_pct:+.1f}%, T vs C (refill) = {t_c_epct:+.1f}%")
