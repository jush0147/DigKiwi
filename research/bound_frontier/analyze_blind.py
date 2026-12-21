#!/usr/bin/env python3
"""Analyze paired N=128 blind evaluation results for bound-frontier study (Neon)."""
import csv
import json
import random
import statistics
import sys
from collections import defaultdict


def bootstrap_ci(diffs, n_boot=10000, seed=20261221):
    rng = random.Random(seed)
    n = len(diffs)
    means = []
    for _ in range(n_boot):
        s = sum(diffs[rng.randrange(n)] for _ in range(n))
        means.append(s / n)
    means.sort()
    lo = means[int(0.025 * n_boot)]
    hi = means[int(0.975 * n_boot)]
    return lo, hi


def main():
    csv_path = sys.argv[1] if len(sys.argv) > 1 else "research/bound_frontier/blind_128.csv"
    out_json = sys.argv[2] if len(sys.argv) > 2 else "research/bound_frontier/blind_128_summary.json"

    by_target = defaultdict(list)
    with open(csv_path, newline="") as f:
        for row in csv.DictReader(f):
            t = int(row["target"])
            by_target[t].append({
                "seed": row["seed"],
                "status": row["status"],
                "pieces": int(row["pieces"]),
                "supply_lock": int(row["supply_lock"]),
                "prod_lock": int(row["prod_lock"]),
                "srs8k_lock": int(row["srs8k_lock"]),
                "srs32k_lock": int(row["srs32k_lock"]),
                "srs8k_cert_us": int(row["srs8k_cert_us"]),
                "srs8k_saved_wide_us": int(row["srs8k_saved_wide_us"]),
                "srs32k_cert_us": int(row["srs32k_cert_us"]),
                "srs32k_saved_wide_us": int(row["srs32k_saved_wide_us"]),
                "srs8k_max_call_us": int(row["srs8k_max_call_us"]),
                "srs32k_max_call_us": int(row["srs32k_max_call_us"]),
                "self_false_stops": int(row["self_false_stops"]),
            })

    summary = {}
    for target in sorted(by_target):
        rows = by_target[target]
        n = len(rows)
        finishes = sum(1 for r in rows if r["status"] == "finish")
        mean_pieces = statistics.mean(r["pieces"] for r in rows)
        total_false = sum(r["self_false_stops"] for r in rows)

        sup = [r["supply_lock"] for r in rows]
        prod = [r["prod_lock"] for r in rows]
        s8 = [r["srs8k_lock"] for r in rows]
        s32 = [r["srs32k_lock"] for r in rows]

        def arm_stats(vals, cert_key=None, saved_key=None, max_key=None):
            d_prod = [v - p for v, p in zip(vals, prod)]
            d_sup = [v - u for v, u in zip(vals, sup)]
            lo_p, hi_p = bootstrap_ci(d_prod)
            lo_s, hi_s = bootstrap_ci(d_sup)
            earlier = sum(1 for d in d_prod if d < 0)
            tied = sum(1 for d in d_prod if d == 0)
            later = sum(1 for d in d_prod if d > 0)
            res = {
                "mean_stop_lock": round(statistics.mean(vals), 4),
                "sd_stop_lock": round(statistics.stdev(vals), 4),
                "delta_vs_prod": round(statistics.mean(d_prod), 4),
                "ci95_vs_prod": [round(lo_p, 4), round(hi_p, 4)],
                "delta_vs_supply": round(statistics.mean(d_sup), 4),
                "ci95_vs_supply": [round(lo_s, 4), round(hi_s, 4)],
                "earlier_tied_later_vs_prod": [earlier, tied, later],
                "max_single_game_gain_vs_prod": min(d_prod),
                "live_4pps_saved_ms_per_game_vs_prod": round(-250.0 * statistics.mean(d_prod), 2),
            }
            if cert_key:
                cert_ms = statistics.mean(r[cert_key] for r in rows) / 1000.0
                saved_ms = statistics.mean(r[saved_key] for r in rows) / 1000.0
                max_call_ms = max(r[max_key] for r in rows) / 1000.0
                res["mean_cert_ms_per_game"] = round(cert_ms, 3)
                res["mean_saved_wide_ms_per_game"] = round(saved_ms, 3)
                res["net_offline_cpu_saved_ms_per_game"] = round(saved_ms - cert_ms, 3)
                res["max_single_call_ms"] = round(max_call_ms, 3)
            return res

        t_summary = {
            "n_games": n,
            "finishes": finishes,
            "mean_wide_v2_pieces": round(mean_pieces, 4),
            "self_target_false_stops": total_false,
            "supply": arm_stats(sup),
            "prod_combo": arm_stats(prod),
            "prod_or_fast_srs_8k": arm_stats(s8, "srs8k_cert_us", "srs8k_saved_wide_us", "srs8k_max_call_us"),
            "prod_or_fast_srs_32k": arm_stats(s32, "srs32k_cert_us", "srs32k_saved_wide_us", "srs32k_max_call_us"),
        }
        summary[str(target)] = t_summary

        print(f"=== TARGET {target} (N={n}, finishes={finishes}, mean_pieces={mean_pieces:.2f}, self_false={total_false}) ===")
        for name, key in [
            ("Supply-only       ", "supply"),
            ("Prod Combo (8k)   ", "prod_combo"),
            ("Prod|FastSRS-8k   ", "prod_or_fast_srs_8k"),
            ("Prod|FastSRS-32k  ", "prod_or_fast_srs_32k"),
        ]:
            st = t_summary[key]
            extra = ""
            if "mean_cert_ms_per_game" in st:
                extra = (
                    f" | cert={st['mean_cert_ms_per_game']:.2f}ms saved_wide={st['mean_saved_wide_ms_per_game']:.2f}ms "
                    f"net_cpu={st['net_offline_cpu_saved_ms_per_game']:+.2f}ms live_4pps={st['live_4pps_saved_ms_per_game_vs_prod']:+.1f}ms "
                    f"max_call={st['max_single_call_ms']:.1f}ms"
                )
            print(
                f"  {name}: mean={st['mean_stop_lock']:.3f} | vs_prod={st['delta_vs_prod']:+.4f} "
                f"CI95={st['ci95_vs_prod']} (E/T/L={st['earlier_tied_later_vs_prod']}){extra}"
            )

    with open(out_json, "w") as f:
        json.dump(summary, f, indent=2)
    print(f"Wrote {out_json}")


if __name__ == "__main__":
    main()
