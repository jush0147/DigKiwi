#!/usr/bin/env python3
"""Analyze closed-loop N=64 Latin-square paired blind benchmark for wide_v2 reuse (Neon)."""
import csv
import json
import random
import statistics
import sys


def bootstrap_ci(vals, n_boot=10000, seed=20261221):
    rng = random.Random(seed)
    n = len(vals)
    means = [sum(vals[rng.randrange(n)] for _ in range(n)) / n for _ in range(n_boot)]
    means.sort()
    return means[int(0.025 * n_boot)], means[int(0.975 * n_boot)]


def main():
    csv_path = sys.argv[1] if len(sys.argv) > 1 else "research/wide_reuse/blind_64.csv"
    out_json = sys.argv[2] if len(sys.argv) > 2 else "research/wide_reuse/blind_64_summary.json"
    rows = list(csv.DictReader(open(csv_path, newline="")))
    n = len(rows)
    total_locks = sum(int(r["none_pieces"]) for r in rows)
    finishes = sum(1 for r in rows if r["none_status"] == "finish")

    none_ms = [int(r["none_us"]) / 1000.0 for r in rows]
    wd1_ms = [int(r["wd1_us"]) / 1000.0 for r in rows]
    sd1_ms = [int(r["sd1_us"]) / 1000.0 for r in rows]

    def summarize(prefix, ms_list):
        diffs = [m - b for m, b in zip(ms_list, none_ms)]
        pcts = [100.0 * (m - b) / b for m, b in zip(ms_list, none_ms)]
        lo_d, hi_d = bootstrap_ci(diffs)
        lo_p, hi_p = bootstrap_ci(pcts)
        exact_games = sum(int(r[f"{prefix}_exact_match"]) for r in rows)
        piece_diffs = [int(r[f"{prefix}_pieces"]) - int(r["none_pieces"]) for r in rows]
        divs = [(int(r["idx"]), r["seed"], int(r[f"{prefix}_first_div"]), int(r[f"{prefix}_pieces"]) - int(r["none_pieces"]))
                for r in rows if int(r[f"{prefix}_exact_match"]) == 0]
        hits = sum(int(r[f"{prefix}_hits"]) for r in rows)
        tot = sum(int(r[f"{prefix}_total"]) for r in rows)
        p50 = statistics.median(int(r[f"{prefix}_p50"]) for r in rows) / 1000.0
        p99 = statistics.median(int(r[f"{prefix}_p99"]) for r in rows) / 1000.0
        return {
            "mean_ms_per_game": round(statistics.mean(ms_list), 2),
            "delta_ms_vs_none": round(statistics.mean(diffs), 2),
            "ci95_delta_ms": [round(lo_d, 2), round(hi_d, 2)],
            "mean_pct_vs_none": round(statistics.mean(pcts), 3),
            "ci95_pct": [round(lo_p, 3), round(hi_p, 3)],
            "faster_games": sum(1 for d in diffs if d < 0),
            "exact_match_games": exact_games,
            "divergent_games": divs,
            "mean_piece_diff": round(statistics.mean(piece_diffs), 4),
            "d1_hit_rate_pct": round(100.0 * hits / max(tot, 1), 2),
            "median_game_p50_ms": round(p50, 3),
            "median_game_p99_ms": round(p99, 3),
        }

    summary = {
        "n_games": n,
        "finishes": finishes,
        "total_locks_none": total_locks,
        "mean_pieces_none": round(total_locks / n, 4),
        "none": {
            "mean_ms_per_game": round(statistics.mean(none_ms), 2),
            "median_game_p50_ms": round(statistics.median(int(r["none_p50"]) for r in rows) / 1000.0, 3),
            "median_game_p99_ms": round(statistics.median(int(r["none_p99"]) for r in rows) / 1000.0, 3),
        },
        "world_d1": summarize("wd1", wd1_ms),
        "split_d1": summarize("sd1", sd1_ms),
    }
    with open(out_json, "w") as f:
        json.dump(summary, f, indent=2)

    print(f"=== CLOSED-LOOP N={n} PAIRED BLIND (finishes={finishes}/{n}, total_locks={total_locks}, mean_pieces={total_locks/n:.2f}) ===")
    print(f"  None (stock) : {summary['none']['mean_ms_per_game']:.1f} ms/g | P50={summary['none']['median_game_p50_ms']:.2f} ms, P99={summary['none']['median_game_p99_ms']:.2f} ms")
    for label, key in [("WorldD1      ", "world_d1"), ("SplitD1      ", "split_d1")]:
        s = summary[key]
        print(
            f"  {label}: {s['mean_ms_per_game']:.1f} ms/g | Δ={s['delta_ms_vs_none']:+.1f} ms {s['ci95_delta_ms']} "
            f"({s['mean_pct_vs_none']:+.2f}% {s['ci95_pct']}) | faster={s['faster_games']}/{n} | "
            f"exact={s['exact_match_games']}/{n} (Δpcs={s['mean_piece_diff']:+.4f}) | d1_hit={s['d1_hit_rate_pct']:.1f}% | "
            f"P50={s['median_game_p50_ms']:.2f}ms P99={s['median_game_p99_ms']:.2f}ms"
        )
        if s["divergent_games"]:
            print(f"    divergent: {s['divergent_games'][:5]}")


if __name__ == "__main__":
    main()
