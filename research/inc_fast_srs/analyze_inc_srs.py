#!/usr/bin/env python3
"""Analyze paired N=128 blind evaluation for Cross-Lock Incremental IncFastSRS (Neon)."""
import csv
import json
import random
import statistics
import sys
from collections import defaultdict


def bootstrap_ci(vals, n_boot=10000, seed=20261221):
    rng = random.Random(seed)
    n = len(vals)
    means = [sum(vals[rng.randrange(n)] for _ in range(n)) / n for _ in range(n_boot)]
    means.sort()
    return means[int(0.025 * n_boot)], means[int(0.975 * n_boot)]


def main():
    csv_path = sys.argv[1] if len(sys.argv) > 1 else "research/inc_fast_srs/blind_128.csv"
    out_json = sys.argv[2] if len(sys.argv) > 2 else "research/inc_fast_srs/blind_128_summary.json"

    by_target = defaultdict(list)
    with open(csv_path, newline="") as f:
        for r in csv.DictReader(f):
            by_target[int(r["target"])].append(r)

    summary = {}
    for target in sorted(by_target):
        rows = by_target[target]
        n = len(rows)
        finishes = sum(1 for r in rows if r["status"] == "finish")
        mean_pcs = statistics.mean(int(r["pieces"]) for r in rows)
        self_false = sum(int(r["self_false"]) for r in rows)
        prod = [int(r["prod_lock"]) for r in rows]

        t_res = {
            "n_games": n,
            "finishes": finishes,
            "mean_wide_v2_pieces": round(mean_pcs, 4),
            "self_target_false_stops": self_false,
            "prod_mean_stop": round(statistics.mean(prod), 4),
        }

        print(f"=== TARGET {target} (N={n}, finishes={finishes}/{n}, mean_pcs={mean_pcs:.2f}, self_false={self_false}, prod={statistics.mean(prod):.3f}) ===")
        for label, pfx in [
            ("Stateless-8k", "st8k"),
            ("Inc-4k      ", "inc4k"),
            ("Inc-8k      ", "inc8k"),
            ("Inc-16k     ", "inc16k"),
        ]:
            locks = [int(r[f"{pfx}_lock"]) for r in rows]
            certs = [int(r[f"{pfx}_cert_us"]) / 1000.0 for r in rows]
            saved = [int(r[f"{pfx}_saved_us"]) / 1000.0 for r in rows]
            nets = [s - c for s, c in zip(saved, certs)]
            max_call = max(int(r[f"{pfx}_max_us"]) for r in rows) / 1000.0

            d_locks = [l - p for l, p in zip(locks, prod)]
            lo_l, hi_l = bootstrap_ci(d_locks)
            lo_n, hi_n = bootstrap_ci(nets)
            etl = [sum(1 for d in d_locks if d < 0), sum(1 for d in d_locks if d == 0), sum(1 for d in d_locks if d > 0)]

            arm_dict = {
                "mean_stop": round(statistics.mean(locks), 4),
                "delta_vs_prod": round(statistics.mean(d_locks), 4),
                "ci95_delta_locks": [round(lo_l, 4), round(hi_l, 4)],
                "earlier_tied_later": etl,
                "mean_cert_ms": round(statistics.mean(certs), 3),
                "mean_saved_wide_ms": round(statistics.mean(saved), 3),
                "mean_net_cpu_ms": round(statistics.mean(nets), 3),
                "ci95_net_cpu_ms": [round(lo_n, 3), round(hi_n, 3)],
                "live_4pps_saved_ms": round(-250.0 * statistics.mean(d_locks), 2),
                "max_call_ms": round(max_call, 2),
            }
            t_res[pfx] = arm_dict
            print(
                f"  {label}: stop={arm_dict['mean_stop']:.3f} Δ={arm_dict['delta_vs_prod']:+.4f} {arm_dict['ci95_delta_locks']} "
                f"(E/T/L={etl}) | cert={arm_dict['mean_cert_ms']:.2f}ms saved={arm_dict['mean_saved_wide_ms']:.2f}ms "
                f"net={arm_dict['mean_net_cpu_ms']:+.2f}ms {arm_dict['ci95_net_cpu_ms']} | 4pps={arm_dict['live_4pps_saved_ms']:+.1f}ms max={max_call:.1f}ms"
            )

        # Direct head-to-head Inc-8k vs Stateless-8k cert CPU
        d_cert = [(int(r["inc8k_cert_us"]) - int(r["st8k_cert_us"])) / 1000.0 for r in rows]
        lo_c, hi_c = bootstrap_ci(d_cert)
        pct_c = 100.0 * statistics.mean(d_cert) / statistics.mean(int(r["st8k_cert_us"]) / 1000.0 for r in rows)
        t_res["inc8k_vs_st8k_cert_ms"] = {
            "delta_ms": round(statistics.mean(d_cert), 3),
            "ci95_ms": [round(lo_c, 3), round(hi_c, 3)],
            "delta_pct": round(pct_c, 2),
        }
        print(f"  Head-to-head Inc-8k vs Stateless-8k cert CPU: {statistics.mean(d_cert):+.2f}ms [{lo_c:+.2f}, {hi_c:+.2f}] ({pct_c:+.1f}%)")
        summary[str(target)] = t_res

    with open(out_json, "w") as f:
        json.dump(summary, f, indent=2)
    print(f"Wrote {out_json}")


if __name__ == "__main__":
    main()
