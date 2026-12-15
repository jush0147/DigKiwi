#!/usr/bin/env python3
"""
Merge and analyze Run 49542198435: 32 fresh unseen v3.3 seeds (2026180001..=2026180032) x 4 risk-preference arms
(A1_R1_C25, A1_R1_C0, A1_R1_CM25, A1_R1_CM50) = 128 complete 100L games.
"""
import csv
import glob
import math
import os
import statistics

def main():
    files = sorted(glob.glob("/tmp/run_49542198435/**/*.csv", recursive=True))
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
    os.makedirs("research/risk_cvar_v33", exist_ok=True)
    dst = "research/risk_cvar_v33/cvar_sweep_32g_4arms_v33.csv"
    with open(dst, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=header)
        w.writeheader()
        w.writerows(rows)

    arms = ["A1_R1_C25", "A1_R1_C0", "A1_R1_CM25", "A1_R1_CM50"]
    by_arm = {a: {} for a in arms}
    for r in rows:
        by_arm[r["arm"]][int(r["seed"])] = r
    seeds = sorted(by_arm["A1_R1_C25"].keys())

    print(f"CSV: {dst} | Total rows: {len(rows)} | Seeds: {seeds[0]}..={seeds[-1]} (n={len(seeds)}, v3.3 uniform)")
    print("=" * 155)
    print(
        f"{'Arm':11} | {'Clr':5} | {'Mean':6} {'Std':5} {'Med':5} {'p10':5} {'p05':5} {'Min':4} {'Max':4} | "
        f"{'<=180':5} {'<=175':5} {'<=170':5} {'<=165':5} {'<=161':5} | {'FullCPU':7} {'NonOSS':7} | {'Top5 Best Pcs'}"
    )
    print("-" * 155)
    for arm in arms:
        rs = [by_arm[arm][s] for s in seeds]
        clears = sum(1 for r in rs if r["status"].startswith("CLEAR"))
        pcs = sorted(int(r["pieces"]) for r in rs if r["status"].startswith("CLEAR"))
        m = statistics.mean(pcs)
        sd = statistics.stdev(pcs) if len(pcs) > 1 else 0.0
        med = statistics.median(pcs)
        p10 = pcs[max(0, int(0.10 * len(pcs)) - 1)]
        p05 = pcs[max(0, int(0.05 * len(pcs)) - 1)]
        fcpu = statistics.mean(float(r["thread_cpu_s"]) for r in rs)
        ocpu = statistics.mean(float(r["ss_nono_cpu_s"]) for r in rs)
        print(
            f"{arm:11} | {clears:2}/{len(seeds):2} | {m:6.2f} {sd:5.2f} {med:5.1f} {p10:5d} {p05:5d} {pcs[0]:4d} {pcs[-1]:4d} | "
            f"{sum(p<=180 for p in pcs):5d} {sum(p<=175 for p in pcs):5d} {sum(p<=170 for p in pcs):5d} {sum(p<=165 for p in pcs):5d} {sum(p<=161 for p in pcs):5d} | "
            f"{fcpu:7.1f} {ocpu:7.1f} | {pcs[:5]}"
        )

    print("\n=== Paired Seed-by-Seed Comparison vs A1_R1_C25 (negative = FEWER pieces = BETTER) ===")
    for arm in ["A1_R1_C0", "A1_R1_CM25", "A1_R1_CM50"]:
        diffs = [int(by_arm[arm][s]["pieces"]) - int(by_arm["A1_R1_C25"][s]["pieces"]) for s in seeds]
        mean_d = statistics.mean(diffs)
        se_d = statistics.stdev(diffs) / math.sqrt(len(diffs))
        w = sum(1 for d in diffs if d < 0)
        t = sum(1 for d in diffs if d == 0)
        l = sum(1 for d in diffs if d > 0)
        # Check how often arm beats C25 specifically on seeds where min(arm, C25) <= 180
        lt_diffs = [int(by_arm[arm][s]["pieces"]) - int(by_arm["A1_R1_C25"][s]["pieces"])
                    for s in seeds if min(int(by_arm[arm][s]["pieces"]), int(by_arm["A1_R1_C25"][s]["pieces"])) <= 180]
        print(
            f"{arm:11} vs C25 | dPcs = {mean_d:+5.2f} +/- {se_d:4.2f} (W/T/L = {w:2}/{t:2}/{l:2}) "
            f"| on <=180 seeds (n={len(lt_diffs)}): mean_d={statistics.mean(lt_diffs) if lt_diffs else 0:+5.2f}"
        )

if __name__ == "__main__":
    main()
