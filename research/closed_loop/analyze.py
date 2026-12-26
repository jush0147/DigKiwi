#!/usr/bin/env python3
"""Parse all raw outputs in research/closed_loop/results/ and compute exact pooled p100, diffs, 95% CIs, and latency."""
import glob
import math
import re
from collections import defaultdict


def parse_all():
    rows = []
    header_re = re.compile(r"^>>>\s+(\S+)\s+seed=(\d+)\s+locks=(\d+)$")
    val_re = re.compile(
        r"width (\d+) chance (\d+) rows/lock ([0-9.]+) se ([0-9.]+) pieces/100 ([0-9.]+) se ([0-9.]+) resets (\d+) secs (\d+)"
    )
    for path in sorted(glob.glob("research/closed_loop/results/*.txt")):
        cur = None
        with open(path) as f:
            for line in f:
                line = line.strip()
                m = header_re.match(line)
                if m:
                    cur = (m.group(1), int(m.group(2)), int(m.group(3)))
                    continue
                m = val_re.search(line)
                if m and cur is not None:
                    rows.append(
                        {
                            "name": cur[0],
                            "seed": cur[1],
                            "locks_per_t": cur[2],
                            "total_locks": cur[2] * 4,
                            "w": int(m.group(1)),
                            "c": int(m.group(2)),
                            "rpl": float(m.group(3)),
                            "rpl_se": float(m.group(4)),
                            "p100": float(m.group(5)),
                            "p100_se": float(m.group(6)),
                            "resets": int(m.group(7)),
                            "secs": int(m.group(8)),
                        }
                    )
    return rows


def pool(entries):
    n = len(entries)
    rpl = sum(e["rpl"] for e in entries) / n
    rpl_se = math.sqrt(sum(e["rpl_se"] ** 2 for e in entries)) / n
    p100 = 100.0 / rpl
    p100_se = 100.0 * rpl_se / (rpl * rpl)
    tot_locks = sum(e["total_locks"] for e in entries)
    tot_secs = sum(e["secs"] for e in entries)
    wall_ms = 1000.0 * tot_secs / tot_locks
    st_ms = wall_ms * 4.0  # 4 worker threads
    resets = sum(e["resets"] for e in entries)
    return {
        "p100": p100,
        "se": p100_se,
        "locks": tot_locks,
        "wall_ms": wall_ms,
        "st_ms": st_ms,
        "resets": resets,
    }


def diff_ci(a, b):
    d = a["p100"] - b["p100"]
    se = math.sqrt(a["se"] ** 2 + b["se"] ** 2)
    z = d / se
    return d, se, d - 1.96 * se, d + 1.96 * se, z


def main():
    rows = parse_all()
    by_name = defaultdict(list)
    for r in rows:
        by_name[r["name"]].append(r)

    order = ["base_64_32", "replan_fast", "base_256_48", "replan_strong", "replan_on_256"]
    pooled = {}
    print("=== POOLED BLIND RESULTS (seeds 20261228 + 20261229, small.bin+dense.bin) ===")
    for name in order:
        p = pool(by_name[name])
        pooled[name] = p
        per_seed = ", ".join(f"{e['seed']}:{e['p100']:.2f}±{e['p100_se']:.2f}" for e in by_name[name])
        print(
            f"  {name:14s} locks={p['locks']:6d}  p100={p['p100']:.2f} ± {p['se']:.2f}  "
            f"st_ms/lock={p['st_ms']:5.1f}  resets={p['resets']}  [{per_seed}]"
        )

    print("\n=== PAIRWISE DIFFERENCES (negative = fewer pieces = BETTER) ===")
    comps = [
        ("replan_fast", "base_64_32", "Pre-registered Primary 1"),
        ("replan_strong", "base_64_32", "Pre-registered Strong vs 64:32"),
        ("replan_strong", "base_256_48", "Pre-registered Strong vs 256:48"),
        ("replan_on_256", "base_256_48", "Post-hoc Extension vs 256:48"),
    ]
    for a, b, label in comps:
        d, se, lo, hi, z = diff_ci(pooled[a], pooled[b])
        print(f"  {a:14s} - {b:12s} ({label}): {d:+.2f} ± {se:.2f}  95% CI [{lo:+.2f}, {hi:+.2f}]  z={z:+.2f}")


if __name__ == "__main__":
    main()
