#!/usr/bin/env python3
"""
Merge and analyze the 20-shard GitHub Actions Run 49313504289 closed-loop 100L benchmark
(16 fresh unseen Official Jstris 100L seeds 2026150001..=2026150016 x 5 arms = 80 games).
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

def load_csv(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))

def main():
    if len(sys.argv) >= 3 and sys.argv[1] == "--merge":
        rows = merge_csvs(sys.argv[2], sys.argv[3])
        csv_path = sys.argv[3]
    else:
        csv_path = sys.argv[1] if len(sys.argv) > 1 else "research/dir_crn_bai/closed_loop_16g_5arms.csv"
        rows = load_csv(csv_path)

    arms_order = ["Uniform_16", "Uniform_8", "Racing_CRN_M", "Uniform_6", "Racing_CRN_SE"]
    by_arm = {a: {} for a in arms_order}
    for r in rows:
        a = r["arm"]
        s = int(r["seed"])
        by_arm.setdefault(a, {})[s] = r

    seeds = sorted(by_arm["Uniform_16"].keys())
    print(f"CSV: {csv_path} | Total rows: {len(rows)} | Seeds: {seeds[0]}..={seeds[-1]} (n={len(seeds)})")
    print("=" * 155)
    print(
        f"{'Arm':14} | {'Clr':5} | {'MeanPcs':7} {'Med':5} {'Min':4} {'Max':4} | "
        f"{'<=175':5} {'<=170':5} {'<=165':5} {'<=161':5} | "
        f"{'FullCPU(s)':10} {'Spd':5} | {'SafeCPU(s)':10} {'SpdSS':5} | "
        f"{'WEval%':6} {'PNode%':6} | {'ExactU16':8} | {'RSS(MiB)':8}"
    )
    print("-" * 155)

    u16_full_cpu = statistics.mean(float(by_arm["Uniform_16"][s]["thread_cpu_s"]) for s in seeds)
    u16_ss_cpu = statistics.mean(float(by_arm["Uniform_16"][s]["safe_stop_cpu_s"]) for s in seeds)
    u16_pnodes = sum(int(by_arm["Uniform_16"][s]["pimc_nodes"]) for s in seeds)

    for arm in arms_order:
        rs = [by_arm[arm][s] for s in seeds]
        clears = sum(1 for r in rs if r["status"] == "CLEAR")
        pcs = [int(r["pieces"]) for r in rs]
        fcpu = [float(r["thread_cpu_s"]) for r in rs]
        scpu = [float(r["safe_stop_cpu_s"]) for r in rs]
        we = sum(int(r["pimc_world_evals"]) for r in rs)
        wm = sum(int(r["pimc_max_world_evals"]) for r in rs)
        pn = sum(int(r["pimc_nodes"]) for r in rs)
        rss = max(int(r["peak_rss_kib"]) for r in rs) / 1024.0

        exact_u16 = 0
        for s in seeds:
            r = by_arm[arm][s]
            u = by_arm["Uniform_16"][s]
            if (
                r["pieces"] == u["pieces"]
                and r["pimc_turns"] == u["pimc_turns"]
                and r["s1_nodes"] == u["s1_nodes"]
                and r["safe_stop_turn"] == u["safe_stop_turn"]
            ):
                exact_u16 += 1

        m_pcs = statistics.mean(pcs)
        med_pcs = statistics.median(pcs)
        m_fcpu = statistics.mean(fcpu)
        m_scpu = statistics.mean(scpu)
        le175 = sum(1 for p in pcs if p <= 175)
        le170 = sum(1 for p in pcs if p <= 170)
        le165 = sum(1 for p in pcs if p <= 165)
        le161 = sum(1 for p in pcs if p <= 161)
        # For Uniform_6/8, w_max in CSV is eval_k*6 or eval_k*8, so compare against Uniform_16's w_max
        u16_wm = sum(int(by_arm["Uniform_16"][s]["pimc_max_world_evals"]) for s in seeds)
        we_pct = 100.0 * we / max(1, u16_wm)
        pn_pct = 100.0 * pn / max(1, u16_pnodes)

        print(
            f"{arm:14} | {clears:2}/{len(seeds):2} | {m_pcs:7.2f} {med_pcs:5.1f} {min(pcs):4d} {max(pcs):4d} | "
            f"{le175:5d} {le170:5d} {le165:5d} {le161:5d} | "
            f"{m_fcpu:10.2f} {u16_full_cpu/m_fcpu:4.2f}x | {m_scpu:10.2f} {u16_ss_cpu/m_scpu:4.2f}x | "
            f"{we_pct:5.1f}% {pn_pct:5.1f}% | {exact_u16:2}/{len(seeds):2}     | {rss:7.2f}"
        )

    print("\n=== Paired Seed-by-Seed Differences (A - B; negative = A uses FEWER pieces = BETTER) ===")
    pairs = [
        ("Racing_CRN_M", "Uniform_16"),
        ("Racing_CRN_M", "Uniform_6"),
        ("Racing_CRN_M", "Uniform_8"),
        ("Racing_CRN_SE", "Uniform_16"),
        ("Racing_CRN_SE", "Uniform_6"),
        ("Racing_CRN_SE", "Uniform_8"),
        ("Uniform_6", "Uniform_16"),
        ("Uniform_8", "Uniform_16"),
    ]
    for a, b in pairs:
        diffs = [int(by_arm[a][s]["pieces"]) - int(by_arm[b][s]["pieces"]) for s in seeds]
        cpu_a = statistics.mean(float(by_arm[a][s]["thread_cpu_s"]) for s in seeds)
        cpu_b = statistics.mean(float(by_arm[b][s]["thread_cpu_s"]) for s in seeds)
        ss_a = statistics.mean(float(by_arm[a][s]["safe_stop_cpu_s"]) for s in seeds)
        ss_b = statistics.mean(float(by_arm[b][s]["safe_stop_cpu_s"]) for s in seeds)
        mean_d = statistics.mean(diffs)
        se_d = statistics.stdev(diffs) / math.sqrt(len(diffs)) if len(diffs) > 1 else 0.0
        wins = sum(1 for d in diffs if d < 0)
        ties = sum(1 for d in diffs if d == 0)
        losses = sum(1 for d in diffs if d > 0)
        print(
            f"{a:14} vs {b:10} | dPcs={mean_d:+6.2f} +/- {se_d:4.2f} (W/T/L={wins:2}/{ties:2}/{losses:2}) "
            f"| FullCPU={cpu_a/cpu_b:.3f}x ({cpu_b/cpu_a:.2f}x faster) | SafeCPU={ss_a/ss_b:.3f}x ({ss_b/ss_a:.2f}x faster)"
        )

    print("\n=== Per-Seed Piece & Exact-Match Matrix ===")
    print(f"{'Seed':10} | {'U16':4} {'U8':4} {'CRN_M':5} {'U6':4} {'CRN_SE':6} | {'M==U16':6} {'SE==U16':7}")
    print("-" * 62)
    for s in seeds:
        u16 = by_arm["Uniform_16"][s]
        u8 = by_arm["Uniform_8"][s]
        cm = by_arm["Racing_CRN_M"][s]
        u6 = by_arm["Uniform_6"][s]
        cse = by_arm["Racing_CRN_SE"][s]
        m_eq = "YES" if (cm["pieces"] == u16["pieces"] and cm["s1_nodes"] == u16["s1_nodes"]) else "no"
        se_eq = "YES" if (cse["pieces"] == u16["pieces"] and cse["s1_nodes"] == u16["s1_nodes"]) else "no"
        print(
            f"{s:10d} | {int(u16['pieces']):4d} {int(u8['pieces']):4d} {int(cm['pieces']):5d} {int(u6['pieces']):4d} {int(cse['pieces']):6d} | {m_eq:6} {se_eq:7}"
        )

if __name__ == "__main__":
    main()
