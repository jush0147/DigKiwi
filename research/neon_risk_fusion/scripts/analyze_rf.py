#!/usr/bin/env python3
"""
Pure Python stdlib statistical analysis for Neon's 10-col Risk-Fusion blind test
(128 paired OS-random seeds x 6 modes = 768 games).
"""
import csv
import json
import math
import random
import statistics
from pathlib import Path

CSV_PATH = Path("research/neon_risk_fusion/results/rf_10col_128g.csv")
OUT_PATH = Path("research/neon_risk_fusion/results/rf_10col_analysis.json")
MODES = [
    "bag_averse_m08",
    "bag_neutral_00",
    "bag_seek_p08",
    "bag_seek_p20",
    "pimc_neutral_00",
    "pimc_seek_p20",
]


def percentile(vals, q):
    s = sorted(vals)
    idx = (len(s) - 1) * q / 100.0
    lo, hi = math.floor(idx), math.ceil(idx)
    if lo == hi:
        return s[lo]
    return s[lo] + (s[hi] - s[lo]) * (idx - lo)


def boot_ci(diffs, n_boot=10000, rng=None):
    n = len(diffs)
    means = []
    for _ in range(n_boot):
        s = 0.0
        for _ in range(n):
            s += diffs[rng.randrange(n)]
        means.append(s / n)
    means.sort()
    return [means[int(0.025 * n_boot)], means[int(0.975 * n_boot)]]


def main():
    by_mode = {m: {} for m in MODES}
    all_rows = 0
    with CSV_PATH.open() as f:
        for r in csv.DictReader(f):
            all_rows += 1
            by_mode[r["mode"]][int(r["seed_idx"])] = {
                "pieces": int(r["pieces"]),
                "finished": int(r["finished"]),
                "top_out": int(r["top_out"]),
                "o_locks": int(r["o_locks"]),
                "non_o_z": int(r["non_o_z"]),
                "max_cap_h": int(r["max_cap_h"]),
                "cpu_ms": int(r["cpu_ms"]),
            }

    rng = random.Random(20261221)
    summary = {"total_rows": all_rows, "modes": {}, "paired_contrasts": {}}

    print(f"=== 10-Col Risk-Fusion Blind Analysis ({all_rows} rows) ===")
    for m in MODES:
        recs = by_mode[m]
        n_total = len(recs)
        fin = [v for v in recs.values() if v["finished"] == 1]
        n_fin = len(fin)
        topouts = sum(v["top_out"] for v in recs.values())
        pcs = [float(v["pieces"]) for v in fin]
        mu = statistics.fmean(pcs)
        sd = statistics.stdev(pcs)
        skew = sum(((x - mu) / sd) ** 3 for x in pcs) / len(pcs)
        spcs = sorted(pcs)
        k5 = max(1, round(0.05 * len(spcs)))
        cvar5 = statistics.fmean(spcs[:k5])
        h175 = sum(1 for x in pcs if x <= 175)
        h178 = sum(1 for x in pcs if x <= 178)
        h180 = sum(1 for x in pcs if x <= 180)
        cpu = statistics.fmean([float(v["cpu_ms"]) for v in recs.values()])
        print(
            f"  {m:16}: fin={n_fin:3}/{n_total} topout={topouts} mean={mu:.3f} sd={sd:.3f} "
            f"skew={skew:+.3f} min={int(spcs[0])} p5={percentile(pcs,5):.1f} p10={percentile(pcs,10):.1f} "
            f"cvar5={cvar5:.2f} <=175:{h175} <=178:{h178} <=180:{h180} ms={cpu:.1f}"
        )
        summary["modes"][m] = {
            "total": n_total,
            "finished": n_fin,
            "top_out": topouts,
            "mean": mu,
            "sd": sd,
            "skew": skew,
            "min": spcs[0],
            "max": spcs[-1],
            "p5": percentile(pcs, 5),
            "p10": percentile(pcs, 10),
            "median": statistics.median(pcs),
            "cvar5": cvar5,
            "hit_175": h175,
            "hit_178": h178,
            "hit_180": h180,
            "mean_o_locks": statistics.fmean([float(v["o_locks"]) for v in fin]),
            "mean_non_o_z": statistics.fmean([float(v["non_o_z"]) for v in fin]),
            "mean_cpu_ms": cpu,
        }

    pairs = [
        ("bag_averse_m08_vs_bag_neutral_00", "bag_averse_m08", "bag_neutral_00"),
        ("bag_seek_p08_vs_bag_neutral_00", "bag_seek_p08", "bag_neutral_00"),
        ("bag_seek_p20_vs_bag_neutral_00", "bag_seek_p20", "bag_neutral_00"),
        ("pimc_seek_p20_vs_pimc_neutral_00", "pimc_seek_p20", "pimc_neutral_00"),
        ("pimc_neutral_00_vs_bag_neutral_00", "pimc_neutral_00", "bag_neutral_00"),
        ("pimc_seek_p20_vs_bag_seek_p20", "pimc_seek_p20", "bag_seek_p20"),
    ]
    print("\n--- Paired Differences (negative = first mode fewer pieces / better) ---")
    for label, a, b in pairs:
        common = [
            i for i in by_mode[a]
            if i in by_mode[b] and by_mode[a][i]["finished"] == 1 and by_mode[b][i]["finished"] == 1
        ]
        diffs = [by_mode[a][i]["pieces"] - by_mode[b][i]["pieces"] for i in common]
        dm = statistics.fmean(diffs)
        ci = boot_ci(diffs, 10000, rng)
        w = sum(1 for d in diffs if d < 0)
        t = sum(1 for d in diffs if d == 0)
        l = sum(1 for d in diffs if d > 0)
        print(f"  {label:36}: n={len(diffs):3} Δ={dm:+.3f} 95%CI=[{ci[0]:+.3f}, {ci[1]:+.3f}] W/T/L={w}/{t}/{l}")
        summary["paired_contrasts"][label] = {
            "n_both_fin": len(diffs),
            "mean_diff": dm,
            "boot_ci95": ci,
            "wins": w,
            "ties": t,
            "losses": l,
        }

    # Key interaction contrast: (pimc_seek_p20 - pimc_neutral_00) - (bag_seek_p20 - bag_neutral_00)
    common_all4 = [
        i for i in by_mode["bag_neutral_00"]
        if all(
            by_mode[m][i]["finished"] == 1
            for m in ("bag_neutral_00", "bag_seek_p20", "pimc_neutral_00", "pimc_seek_p20")
        )
    ]
    int_diffs = [
        (by_mode["pimc_seek_p20"][i]["pieces"] - by_mode["pimc_neutral_00"][i]["pieces"])
        - (by_mode["bag_seek_p20"][i]["pieces"] - by_mode["bag_neutral_00"][i]["pieces"])
        for i in common_all4
    ]
    im = statistics.fmean(int_diffs)
    ici = boot_ci(int_diffs, 10000, rng)
    print(
        f"\n  INTERACTION (PIMC tilt - Bag tilt): n={len(int_diffs)} Δ_int={im:+.3f} "
        f"95%CI=[{ici[0]:+.3f}, {ici[1]:+.3f}]"
    )
    summary["interaction_pimc_minus_bag_tilt_p20"] = {
        "n_all4_fin": len(int_diffs),
        "mean_diff": im,
        "boot_ci95": ici,
    }

    OUT_PATH.write_text(json.dumps(summary, indent=2) + "\n")
    print(f"\nSaved {OUT_PATH}")


if __name__ == "__main__":
    main()
