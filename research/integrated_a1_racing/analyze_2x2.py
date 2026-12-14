#!/usr/bin/env python3
"""
Merge and analyze Astra + Neon 2x2 Factorial + Verify Benchmark (Run 49320529108):
  - Arms: A0_R0 (L0_Formal), A1_R0 (A1 only), A0_R1 (Racing_CRN_M only), A1_R1 (Integrated),
          plus A1V_R0 and A1V_R1 (live differential LandingCache::Verify).
  - Verifies exact 128-bit turn-by-turn trajectory hash identity (never conflating summary stats with trajectory identity!).
  - Measures actual combined speedup vs naive product (never multiplying individual speedups!).
"""
import csv
import glob
import math
import os
import statistics
import sys

def merge_csvs(src_dir, dst_csv):
    files = sorted(glob.glob(os.path.join(src_dir, "**", "*.csv"), recursive=True))
    rows = []
    header = None
    for fp in files:
        with open(fp, newline="") as f:
            r = csv.DictReader(f)
            if header is None:
                header = r.fieldnames
            for row in r:
                rows.append(row)
    rows.sort(key=lambda x: (x["arm"], int(x["seed"])))
    os.makedirs(os.path.dirname(dst_csv), exist_ok=True)
    with open(dst_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=header)
        w.writeheader()
        w.writerows(rows)
    return rows

def main():
    if len(sys.argv) >= 3 and sys.argv[1] == "--merge":
        rows = merge_csvs(sys.argv[2], sys.argv[3])
        csv_path = sys.argv[3]
    else:
        csv_path = sys.argv[1]
        with open(csv_path, newline="") as f:
            rows = list(csv.DictReader(f))

    by_arm = {}
    for r in rows:
        by_arm.setdefault(r["arm"], {})[int(r["seed"])] = r

    seeds = sorted(by_arm["A0_R0"].keys())
    arms_2x2 = ["A0_R0", "A1_R0", "A0_R1", "A1_R1"]
    print(f"CSV: {csv_path} | Total rows: {len(rows)} | Seeds: {seeds[0]}..={seeds[-1]} (n={len(seeds)}, v3.3 uniform first-bag)")
    print("=" * 162)
    print(
        f"{'Arm':7} | {'Clr':5} | {'MeanPcs':7} {'Med':5} {'Min':4} {'Max':4} | "
        f"{'<=175':5} {'<=170':5} {'<=161':5} | "
        f"{'FullCPU':8} {'Spd':5} | {'NaiveSS':8} {'SpdN':5} | {'NonOSS':8} {'SpdO':5} | "
        f"{'TotNodes':10} {'NodeSpd':7} | {'RSS(MiB)':8}"
    )
    print("-" * 162)

    base_fcpu = statistics.mean(float(by_arm["A0_R0"][s]["thread_cpu_s"]) for s in seeds)
    base_ncpu = statistics.mean(float(by_arm["A0_R0"][s]["ss_naive_cpu_s"]) for s in seeds)
    base_ocpu = statistics.mean(float(by_arm["A0_R0"][s]["ss_nono_cpu_s"]) for s in seeds)
    base_nodes = sum(int(by_arm["A0_R0"][s]["s1_nodes"]) + int(by_arm["A0_R0"][s]["pimc_nodes"]) for s in seeds)

    stats_map = {}
    for arm in arms_2x2:
        rs = [by_arm[arm][s] for s in seeds]
        clears = sum(1 for r in rs if r["status"].startswith("CLEAR"))
        pcs = [int(r["pieces"]) for r in rs]
        fcpu = statistics.mean(float(r["thread_cpu_s"]) for r in rs)
        ncpu = statistics.mean(float(r["ss_naive_cpu_s"]) for r in rs)
        ocpu = statistics.mean(float(r["ss_nono_cpu_s"]) for r in rs)
        tot_n = sum(int(r["s1_nodes"]) + int(r["pimc_nodes"]) for r in rs)
        rss = max(int(r["peak_rss_kib"]) for r in rs) / 1024.0
        stats_map[arm] = (fcpu, ncpu, ocpu, tot_n, pcs)
        print(
            f"{arm:7} | {clears:2}/{len(seeds):2} | {statistics.mean(pcs):7.2f} {statistics.median(pcs):5.1f} {min(pcs):4d} {max(pcs):4d} | "
            f"{sum(p<=175 for p in pcs):5d} {sum(p<=170 for p in pcs):5d} {sum(p<=161 for p in pcs):5d} | "
            f"{fcpu:8.2f} {base_fcpu/fcpu:4.2f}x | {ncpu:8.2f} {base_ncpu/ncpu:4.2f}x | {ocpu:8.2f} {base_ocpu/ocpu:4.2f}x | "
            f"{tot_n:10d} {base_nodes/tot_n:6.2f}x | {rss:7.2f}"
        )

    print("\n=== Strict Turn-by-Turn Trajectory Hash Identity (128-bit FNV-1a over every move, rating, inputs) ===")
    a1_r0_eq = sum(1 for s in seeds if by_arm["A1_R0"][s]["traj_hash128"] == by_arm["A0_R0"][s]["traj_hash128"])
    a1_r1_eq = sum(1 for s in seeds if by_arm["A1_R1"][s]["traj_hash128"] == by_arm["A0_R1"][s]["traj_hash128"])
    r1_r0_eq = sum(1 for s in seeds if by_arm["A0_R1"][s]["traj_hash128"] == by_arm["A0_R0"][s]["traj_hash128"])
    int_r0_eq = sum(1 for s in seeds if by_arm["A1_R1"][s]["traj_hash128"] == by_arm["A0_R0"][s]["traj_hash128"])
    print(f"A1_R0 == A0_R0 (exact turn-by-turn): {a1_r0_eq}/{len(seeds)}")
    print(f"A1_R1 == A0_R1 (exact turn-by-turn): {a1_r1_eq}/{len(seeds)}")
    print(f"A0_R1 == A0_R0 (exact turn-by-turn): {r1_r0_eq}/{len(seeds)}")
    print(f"A1_R1 == A0_R0 (exact turn-by-turn): {int_r0_eq}/{len(seeds)}")

    if "A1V_R0" in by_arm:
        v_seeds = sorted(by_arm["A1V_R0"].keys())
        v0_eq = sum(1 for s in v_seeds if by_arm["A1V_R0"][s]["traj_hash128"] == by_arm["A0_R0"][s]["traj_hash128"])
        v1_eq = sum(1 for s in v_seeds if by_arm["A1V_R1"][s]["traj_hash128"] == by_arm["A0_R1"][s]["traj_hash128"])
        print(f"Live LandingCache::Verify: A1V_R0 == A0_R0: {v0_eq}/{len(v_seeds)} | A1V_R1 == A0_R1: {v1_eq}/{len(v_seeds)}")

    print("\n=== 2x2 Speedup Composition Check (Actual Combined vs Naive Product) ===")
    for label, idx in [("Full-Game Thread CPU", 0), ("Safe-Stop Naive (n+r>161) CPU", 1), ("Safe-Stop Non-O Bound CPU", 2)]:
        s_a1 = stats_map["A0_R0"][idx] / stats_map["A1_R0"][idx]
        s_r1 = stats_map["A0_R0"][idx] / stats_map["A0_R1"][idx]
        s_both = stats_map["A0_R0"][idx] / stats_map["A1_R1"][idx]
        s_a1_on_r1 = stats_map["A0_R1"][idx] / stats_map["A1_R1"][idx]
        print(
            f"{label:30} | A1_only={s_a1:.3f}x | R1_only={s_r1:.3f}x | naive_prod={s_a1*s_r1:.3f}x | "
            f"ACTUAL_A1+R1={s_both:.3f}x | marginal_A1_on_R1={s_a1_on_r1:.3f}x ({100*(1-1/s_a1_on_r1):+.2f}%)"
        )

    print("\n=== Paired Piece Comparison (A1_R1 vs A0_R0) ===")
    diffs = [int(by_arm["A1_R1"][s]["pieces"]) - int(by_arm["A0_R0"][s]["pieces"]) for s in seeds]
    mean_d = statistics.mean(diffs)
    se_d = statistics.stdev(diffs) / math.sqrt(len(diffs)) if len(diffs) > 1 else 0.0
    w = sum(1 for d in diffs if d < 0)
    t = sum(1 for d in diffs if d == 0)
    l = sum(1 for d in diffs if d > 0)
    print(f"A1_R1 vs A0_R0: dPcs = {mean_d:+.2f} +/- {se_d:.2f} (W/T/L = {w}/{t}/{l})")

    print("\n=== Per-Seed Summary ===")
    print(f"{'Seed':10} | {'A0_R0':5} {'A1_R0':5} {'A0_R1':5} {'A1_R1':5} | {'A1==A0(R0)':10} {'A1==A0(R1)':10} {'R1==R0':6} | {'NonO_Turn(R1)':13}")
    print("-" * 82)
    for s in seeds:
        r00, r10, r01, r11 = by_arm["A0_R0"][s], by_arm["A1_R0"][s], by_arm["A0_R1"][s], by_arm["A1_R1"][s]
        e0 = "EXACT" if r10["traj_hash128"] == r00["traj_hash128"] else "DIFF!"
        e1 = "EXACT" if r11["traj_hash128"] == r01["traj_hash128"] else "DIFF!"
        er = "EXACT" if r11["traj_hash128"] == r00["traj_hash128"] else "diff"
        print(
            f"{s:10d} | {int(r00['pieces']):5d} {int(r10['pieces']):5d} {int(r01['pieces']):5d} {int(r11['pieces']):5d} | "
            f"{e0:10} {e1:10} {er:6} | {int(r11['ss_nono_turn']):5d} (naive {int(r11['ss_naive_turn']):3d})"
        )

if __name__ == "__main__":
    main()
