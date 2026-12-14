#!/usr/bin/env python3
"""
Merge and analyze Run 49324156403:
  1. Same-VM ABBA 2x2 timing shards (4 seeds x 4 arms on identical VM/core -> zero cross-runner noise).
  2. 128 fresh unseen v3.3 legal <=161 attempts (2026170001..=2026170128) with A1_R1 + sound non-O early stop.
"""
import csv
import glob
import math
import os
import statistics

def merge_pattern(src_dir, pattern, dst_csv):
    files = sorted(glob.glob(os.path.join(src_dir, "**", pattern), recursive=True))
    rows = []
    header = None
    for fp in files:
        with open(fp, newline="") as f:
            r = csv.DictReader(f)
            if header is None:
                header = r.fieldnames
            for row in r:
                rows.append(row)
    rows.sort(key=lambda x: (int(x["seed"]), x["arm"]))
    os.makedirs(os.path.dirname(dst_csv), exist_ok=True)
    with open(dst_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=header)
        w.writeheader()
        w.writerows(rows)
    return rows

def main():
    samevm_rows = merge_pattern("/tmp/run_49324156403", "samevm_*.csv", "research/integrated_a1_racing/samevm_abba_2x2_4g.csv")
    hunt_rows = merge_pattern("/tmp/run_49324156403", "hunt_*.csv", "research/integrated_a1_racing/hunt_128g_a1r1_v33.csv")

    print("=== 1. SAME-VM ABBA 2x2 TIMING (Zero Cross-Runner Heterogeneity, mode=attempt161, v3.3 uniform) ===")
    by_seed = {}
    for r in samevm_rows:
        by_seed.setdefault(int(r["seed"]), {})[r["arm"]] = r

    seeds = sorted(by_seed.keys())
    print(f"{'Seed':10} | {'A0_R0(s)':8} {'A1_R0(s)':8} {'A1/R0':7} | {'A0_R1(s)':8} {'A1_R1(s)':8} {'A1/R1':7} | {'R1_spd':7} {'A1+R1':7} {'NaiveProd':9} | {'HashMatch':12}")
    print("-" * 115)
    r_a1_r0, r_a1_r1, r_r1, r_both = [], [], [], []
    tot = {a: 0.0 for a in ["A0_R0", "A1_R0", "A0_R1", "A1_R1"]}
    for s in seeds:
        c00 = float(by_seed[s]["A0_R0"]["thread_cpu_s"])
        c10 = float(by_seed[s]["A1_R0"]["thread_cpu_s"])
        c01 = float(by_seed[s]["A0_R1"]["thread_cpu_s"])
        c11 = float(by_seed[s]["A1_R1"]["thread_cpu_s"])
        tot["A0_R0"] += c00
        tot["A1_R0"] += c10
        tot["A0_R1"] += c01
        tot["A1_R1"] += c11
        s_a1_r0 = c00 / c10
        s_a1_r1 = c01 / c11
        s_r1 = c00 / c01
        s_both = c00 / c11
        r_a1_r0.append(s_a1_r0)
        r_a1_r1.append(s_a1_r1)
        r_r1.append(s_r1)
        r_both.append(s_both)
        h_ok = (
            by_seed[s]["A1_R0"]["traj_hash128"] == by_seed[s]["A0_R0"]["traj_hash128"]
            and by_seed[s]["A1_R1"]["traj_hash128"] == by_seed[s]["A0_R1"]["traj_hash128"]
        )
        r1_eq = by_seed[s]["A1_R1"]["traj_hash128"] == by_seed[s]["A0_R0"]["traj_hash128"]
        print(
            f"{s:10d} | {c00:8.2f} {c10:8.2f} {s_a1_r0:6.3f}x | {c01:8.2f} {c11:8.2f} {s_a1_r1:6.3f}x | "
            f"{s_r1:6.3f}x {s_both:6.3f}x {s_a1_r0*s_r1:8.3f}x | A1={'OK' if h_ok else 'NO'} R1={'EQ' if r1_eq else 'diff'}"
        )

    agg_a1_r0 = tot["A0_R0"] / tot["A1_R0"]
    agg_a1_r1 = tot["A0_R1"] / tot["A1_R1"]
    agg_r1 = tot["A0_R0"] / tot["A0_R1"]
    agg_both = tot["A0_R0"] / tot["A1_R1"]
    print("-" * 115)
    print(
        f"{'AGGREGATE':10} | {tot['A0_R0']:8.2f} {tot['A1_R0']:8.2f} {agg_a1_r0:6.3f}x | "
        f"{tot['A0_R1']:8.2f} {tot['A1_R1']:8.2f} {agg_a1_r1:6.3f}x | "
        f"{agg_r1:6.3f}x {agg_both:6.3f}x {agg_a1_r0*agg_r1:8.3f}x | "
        f"A1_on_R0={100*(1-1/agg_a1_r0):+.2f}% A1_on_R1={100*(1-1/agg_a1_r1):+.2f}%"
    )

    print("\n=== 2. 128 FRESH UNSEEN v3.3 LEGAL <=161 ATTEMPTS (A1_R1 + Sound Non-O Early Stop) ===")
    n = len(hunt_rows)
    statuses = {}
    for r in hunt_rows:
        statuses[r["status"]] = statuses.get(r["status"], 0) + 1
    cpus = [float(r["thread_cpu_s"]) for r in hunt_rows]
    turns = [int(r["pieces"]) for r in hunt_rows]
    ds_list = [int(r["ds_cleared"]) for r in hunt_rows]
    rss_max = max(int(r["peak_rss_kib"]) for r in hunt_rows) / 1024.0
    le161 = statuses.get("CLEAR_LE161", 0)
    tot_cpu_h = sum(cpus) / 3600.0
    mean_cpu = statistics.mean(cpus)
    att_per_cpuh = 3600.0 / mean_cpu
    # Exact Clopper-Pearson 95% upper bound for 0/n is 1 - 0.05^(1/n)
    ub95 = 1.0 - (0.05 ** (1.0 / n)) if le161 == 0 else None
    # Closest calls: highest (ds_cleared + (161 - pieces)) or highest stop turn
    best_stop_turns = sorted([(int(r["pieces"]), int(r["ds_cleared"]), int(r["seed"]), r["status"]) for r in hunt_rows], reverse=True)[:5]

    print(f"Total attempts: {n} (seeds {hunt_rows[0]['seed']}..={hunt_rows[-1]['seed']})")
    print(f"Status counts:  {statuses}")
    print(f"<= 161 hits:    {le161}/{n} (95% one-sided upper bound on p_161: {100*ub95:.2f}% if 0 hits; point estimate UNKNOWN)" if ub95 else f"<= 161 hits: {le161}/{n}")
    print(f"Total Thread CPU: {sum(cpus):.1f}s ({tot_cpu_h:.2f} CPU-h) | Mean CPU/attempt: {mean_cpu:.2f}s (med={statistics.median(cpus):.2f}s, min={min(cpus):.2f}s, max={max(cpus):.2f}s)")
    print(f"Throughput:     {att_per_cpuh:.2f} attempts / CPU-hour (vs ~{3600.0/(mean_cpu*agg_both):.2f} attempts/CPU-h for A0_R0+nonO)")
    print(f"Stop turn dist: mean={statistics.mean(turns):.1f} med={statistics.median(turns):.1f} min={min(turns)} max={max(turns)} | ds_cleared mean={statistics.mean(ds_list):.1f} max={max(ds_list)}")
    print(f"Top-5 deepest surviving attempts (stop_turn, ds_cleared, seed, status): {best_stop_turns}")
    print(f"Peak RSS max:   {rss_max:.2f} MiB")

if __name__ == "__main__":
    main()
