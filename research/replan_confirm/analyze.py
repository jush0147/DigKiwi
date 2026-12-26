#!/usr/bin/env python3
"""Parse all 120k-lock blind results in research/replan_confirm/results/ and compute pooled & paired-seed CIs."""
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
    for path in sorted(glob.glob("research/replan_confirm/results/*.txt")):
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
                            "locks": cur[2] * 4,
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
    tot_locks = sum(e["locks"] for e in entries)
    tot_secs = sum(e["secs"] for e in entries)
    st_ms = 4000.0 * tot_secs / tot_locks
    return {"p100": p100, "se": p100_se, "locks": tot_locks, "st_ms": st_ms, "resets": sum(e["resets"] for e in entries)}


def main():
    rows = parse_all()
    by_name = defaultdict(dict)
    for r in rows:
        by_name[r["name"]][r["seed"]] = r

    seeds = sorted(by_name["base_256_48"].keys())
    print("=== PER-SEED PAIRED COMPARISON (20,000 locks/seed, 0 resets) ===")
    diffs = []
    for sd in seeds:
        b = by_name["base_256_48"][sd]
        t = by_name["replan_128_32"][sd]
        d = t["p100"] - b["p100"]
        dse = math.sqrt(t["p100_se"] ** 2 + b["p100_se"] ** 2)
        diffs.append(d)
        print(f"  seed={sd}: base={b['p100']:.2f}±{b['p100_se']:.2f}  replan={t['p100']:.2f}±{t['p100_se']:.2f}  diff={d:+.2f}±{dse:.2f}")

    pb = pool(list(by_name["base_256_48"].values()))
    pt = pool(list(by_name["replan_128_32"].values()))
    d_pool = pt["p100"] - pb["p100"]
    se_pool = math.sqrt(pt["se"] ** 2 + pb["se"] ** 2)
    z_pool = d_pool / se_pool

    # Paired-seed t-test (df = 5, t_{0.975, 5} = 2.5706)
    n = len(diffs)
    mean_d = sum(diffs) / n
    sd_d = math.sqrt(sum((x - mean_d) ** 2 for x in diffs) / (n - 1))
    se_paired = sd_d / math.sqrt(n)
    t_stat = mean_d / se_paired
    t_crit = 2.5705818

    print("\n=== POOLED 120,000-LOCK SUMMARY ===")
    print(f"  base_256_48   : {pb['p100']:.2f} ± {pb['se']:.2f}  ({pb['locks']} locks, st_ms/lock={pb['st_ms']:.1f}, resets={pb['resets']})")
    print(f"  replan_128_32 : {pt['p100']:.2f} ± {pt['se']:.2f}  ({pt['locks']} locks, st_ms/lock={pt['st_ms']:.1f}, resets={pt['resets']})")
    print(f"  Pooled diff   : {d_pool:+.2f} ± {se_pool:.2f}  95% CI [{d_pool - 1.96*se_pool:+.2f}, {d_pool + 1.96*se_pool:+.2f}]  z={z_pool:+.2f}")
    print(f"  Paired 6-seed : {mean_d:+.2f} ± {se_paired:.2f}  95% t-CI [{mean_d - t_crit*se_paired:+.2f}, {mean_d + t_crit*se_paired:+.2f}]  t(5)={t_stat:+.2f}  wins={sum(1 for x in diffs if x < 0)}/{n}")


if __name__ == "__main__":
    main()
