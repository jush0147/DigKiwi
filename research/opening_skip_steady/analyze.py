#!/usr/bin/env python3
"""Analyze opening_skip_audit CSVs (Part A: 5s-leave, Part B: 4t round timing, Part C: full 100L)."""
import csv
import random
import sys
from collections import defaultdict

def load(path):
    by_seed = defaultdict(dict)
    for row in csv.reader(open(path)):
        if not row:
            continue
        arm, seed, status, locks, dug, secs, o12_s, worst, over, plays, o12_p, h = (
            row[0], int(row[1]), row[2], int(row[3]), int(row[4]),
            float(row[5]), float(row[6]), float(row[7]), int(row[8]),
            int(row[9]), int(row[10]), row[11]
        )
        by_seed[seed][arm] = {
            "status": status, "locks": locks, "dug": dug, "secs": secs,
            "o12_secs": o12_s, "worst": worst, "over": over,
            "plays": plays, "o12_plays": o12_p, "hash": h,
        }
    return by_seed

def boot(vals, n_boot=10000, seed=42):
    rng = random.Random(seed)
    n = len(vals)
    m = sum(vals) / n
    bs = sorted(sum(vals[rng.randrange(n)] for _ in range(n)) / n for _ in range(n_boot))
    return m, bs[int(0.025 * n_boot)], bs[int(0.975 * n_boot)]

def analyze_leave(path, arms):
    by_seed = load(path)
    seeds = sorted(s for s, d in by_seed.items() if all(a in d for a in arms))
    print(f"=== LEAVE BENCHMARK ({path}, N={len(seeds)}) ===")
    for a in arms:
        rows = [by_seed[s][a] for s in seeds]
        left = [r for r in rows if r["status"] == "left"]
        done = [r for r in rows if r["status"] == "done"]
        tot_locks = sum(r["locks"] for r in rows)
        tot_secs = sum(r["secs"] for r in rows)
        tot_plays = sum(r["plays"] for r in rows)
        left_plays = sum(r["plays"] for r in left)
        o12_secs = sum(r["o12_secs"] for r in rows)
        o12_locks = sum(min(12, r["locks"]) for r in rows)
        o12_plays = sum(r["o12_plays"] for r in rows)
        over = sum(r["over"] for r in rows)
        le165 = sum(1 for r in done if r["locks"] <= 165)
        print(
            f"  {a:13s}: left={len(left)}/{len(rows)} ({100*len(left)/len(rows):.1f}%) "
            f"done={len(done)} (<=165:{le165}) | locks/rd={tot_locks/len(rows):.2f} "
            f"secs/rd={tot_secs/len(rows):.2f}s | o12_ms/lock={1000*o12_secs/o12_locks:.1f}ms "
            f"| plays_tot={tot_plays} (left={left_plays}, o12={o12_plays}) | >250ms={over}/{tot_locks} ({100*over/tot_locks:.2f}%)"
        )

def analyze_full(path, arms):
    by_seed = load(path)
    seeds = sorted(s for s, d in by_seed.items() if all(a in d for a in arms))
    print(f"=== FULL 100L BENCHMARK ({path}, N={len(seeds)}) ===")
    for a in arms:
        rows = [by_seed[s][a] for s in seeds]
        locks = sum(r["locks"] for r in rows)
        plays = sum(r["plays"] for r in rows)
        o12_p = sum(r["o12_plays"] for r in rows)
        le175 = sum(1 for r in rows if r["locks"] <= 175)
        le180 = sum(1 for r in rows if r["locks"] <= 180)
        print(f"  {a:13s}: mean={locks/len(rows):.3f} <=175:{le175} <=180:{le180} plays/lock={plays/locks:.2f} (o12_plays/game={o12_p/len(rows):.1f})")
    for a in arms[1:]:
        v = [by_seed[s][a]["locks"] - by_seed[s][arms[0]]["locks"] for s in seeds]
        m, lo, hi = boot(v)
        same = sum(1 for s in seeds if by_seed[s][a]["hash"] == by_seed[s][arms[0]]["hash"])
        w, t, l = sum(x < 0 for x in v), sum(x == 0 for x in v), sum(x > 0 for x in v)
        print(f"  {a} - {arms[0]}: {m:+.3f} [{lo:+.3f}, {hi:+.3f}] | W/T/L={w}/{t}/{l} | exact_same_game={same}/{len(seeds)} ({100*same/len(seeds):.1f}%)")

if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "leave":
        analyze_leave(sys.argv[2], sys.argv[3:])
    elif mode == "full":
        analyze_full(sys.argv[2], sys.argv[3:])
