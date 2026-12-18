#!/usr/bin/env python3
"""Pre-registered statistical analysis for the 5,000-seed 4-policy paired evaluation.

Uses Python standard library only. Verifies exact completeness against draw.json,
computes all pre-registered metrics, and writes summary.json + games.csv.gz.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import math
import random
import statistics
from collections import Counter, defaultdict
from pathlib import Path

from generate_seeds import derive_seeds

STRATEGIES = ("flux", "kite", "wide", "pivot")
THRESHOLDS = (161, 165, 170, 175, 180, 185)


def percentile(sorted_vals: list[float], p: float) -> float:
    n = len(sorted_vals)
    if n == 0:
        return 0.0
    pos = (n - 1) * p
    lo = int(math.floor(pos))
    hi = min(n - 1, lo + 1)
    frac = pos - lo
    return sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac


def clopper_pearson_ci(k: int, n: int, alpha: float = 0.05) -> tuple[float, float]:
    """Exact two-sided (1 - alpha) Clopper-Pearson binomial CI via bisection."""
    if n == 0:
        return (0.0, 1.0)

    def binom_cdf(p: float, upper_k: int) -> float:
        # P(X <= upper_k) for X ~ Bin(n, p) using log-space for stability
        if p <= 0.0:
            return 1.0
        if p >= 1.0:
            return 1.0 if upper_k >= n else 0.0
        lp = math.log(p)
        lq = math.log(1.0 - p)
        lg_n = math.lgamma(n + 1)
        total = 0.0
        for i in range(0, upper_k + 1):
            log_pmf = lg_n - math.lgamma(i + 1) - math.lgamma(n - i + 1) + i * lp + (n - i) * lq
            total += math.exp(log_pmf)
        return min(1.0, total)

    def binom_sf(p: float, lower_k: int) -> float:
        # P(X >= lower_k)
        if lower_k <= 0:
            return 1.0
        if p <= 0.0:
            return 0.0
        if p >= 1.0:
            return 1.0
        return max(0.0, 1.0 - binom_cdf(p, lower_k - 1))

    if k == 0:
        lo = 0.0
    else:
        a, b = 0.0, k / n
        for _ in range(60):
            m = 0.5 * (a + b)
            if binom_sf(m, k) < alpha / 2.0:
                a = m
            else:
                b = m
        lo = 0.5 * (a + b)

    if k == n:
        hi = 1.0
    else:
        a, b = k / n, 1.0
        for _ in range(60):
            m = 0.5 * (a + b)
            if binom_cdf(m, k) < alpha / 2.0:
                b = m
            else:
                a = m
        hi = 0.5 * (a + b)

    return (lo, hi)


def one_sided_upper_95(k: int, n: int) -> float:
    if k == 0:
        return 1.0 - 0.05 ** (1.0 / n)
    return clopper_pearson_ci(k, n, alpha=0.10)[1]


def normal_two_sided_p(z: float) -> float:
    return math.erfc(abs(z) / math.sqrt(2.0))


def pearson_r(xs: list[float], ys: list[float]) -> float:
    mx = statistics.mean(xs)
    my = statistics.mean(ys)
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    dx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    dy = math.sqrt(sum((y - my) ** 2 for y in ys))
    return num / (dx * dy) if dx > 0 and dy > 0 else 0.0


def rankdata(vals: list[float]) -> list[float]:
    n = len(vals)
    order = sorted(range(n), key=lambda i: vals[i])
    ranks = [0.0] * n
    i = 0
    while i < n:
        j = i
        while j + 1 < n and vals[order[j + 1]] == vals[order[i]]:
            j += 1
        avg = 0.5 * (i + j) + 1.0
        for k in range(i, j + 1):
            ranks[order[k]] = avg
        i = j + 1
    return ranks


def spearman_rho(xs: list[float], ys: list[float]) -> float:
    return pearson_r(rankdata(xs), rankdata(ys))


def paired_bootstrap_ci(diffs: list[float], resamples: int = 10000, seed: int = 20261218) -> tuple[float, float]:
    rng = random.Random(seed)
    n = len(diffs)
    means = []
    for _ in range(resamples):
        s = 0.0
        for _ in range(n):
            s += diffs[rng.randrange(n)]
        means.append(s / n)
    means.sort()
    return (percentile(means, 0.025), percentile(means, 0.975))


def wilcoxon_signed_rank(diffs: list[float]) -> dict:
    nz = [d for d in diffs if d != 0]
    m = len(nz)
    if m == 0:
        return {"n_nonzero": 0, "z": 0.0, "p_value": 1.0}
    abs_d = [abs(d) for d in nz]
    ranks = rankdata(abs_d)
    w_pos = sum(r for r, d in zip(ranks, nz) if d > 0)
    mean_w = m * (m + 1) / 4.0
    # Tie correction
    tie_counts = Counter(abs_d)
    tie_corr = sum(t * (t * t - 1) for t in tie_counts.values() if t > 1)
    var_w = (m * (m + 1) * (2 * m + 1) - 0.5 * tie_corr) / 24.0
    z = (w_pos - mean_w) / math.sqrt(var_w) if var_w > 0 else 0.0
    return {"n_nonzero": m, "w_pos": round(w_pos, 2), "z": round(z, 4), "p_value": normal_two_sided_p(z)}


def mcnemar_test(a_hits: list[bool], b_hits: list[bool]) -> dict:
    b01 = sum(1 for a, b in zip(a_hits, b_hits) if a and not b)
    b10 = sum(1 for a, b in zip(a_hits, b_hits) if not a and b)
    n = b01 + b10
    if n == 0:
        return {"a_only": 0, "b_only": 0, "p_value": 1.0}
    if n <= 40:
        # Exact two-sided binomial test
        k = min(b01, b10)
        p = min(1.0, 2.0 * sum(math.comb(n, i) for i in range(k + 1)) / (2 ** n))
    else:
        z = (abs(b01 - b10) - 1.0) / math.sqrt(n)
        p = normal_two_sided_p(z)
    return {"a_only": b01, "b_only": b10, "p_value": p}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--draw", type=Path, required=True)
    parser.add_argument("--shards-dir", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()

    manifest = json.loads(args.draw.read_text())
    expected_seeds = derive_seeds(manifest["key"], manifest["total_seeds"])
    expected_set = set(str(s) for s in expected_seeds)
    assert len(expected_set) == manifest["total_seeds"]

    records_by_seed: dict[str, dict[str, dict]] = defaultdict(dict)
    shard_files = sorted(args.shards_dir.glob("shard_*.jsonl.gz"))
    assert len(shard_files) == manifest["shards"], f"expected {manifest['shards']} shards, got {len(shard_files)}"

    total_rows = 0
    for sf in shard_files:
        with gzip.open(sf, "rt") as f:
            for line in f:
                rec = json.loads(line)
                seed = rec["seed"]
                strat = rec["strategy"]
                assert seed in expected_set, f"unexpected seed {seed} in {sf}"
                assert strat in STRATEGIES, f"unexpected strategy {strat}"
                assert strat not in records_by_seed[seed], f"duplicate {(seed, strat)}"
                records_by_seed[seed][strat] = rec
                total_rows += 1

    assert len(records_by_seed) == manifest["total_seeds"]
    assert total_rows == manifest["total_seeds"] * len(STRATEGIES)
    for seed in expected_set:
        assert set(records_by_seed[seed].keys()) == set(STRATEGIES)

    ordered_seeds = [str(s) for s in expected_seeds]
    args.out_dir.mkdir(parents=True, exist_ok=True)

    # Write combined compact CSV.gz for reproducibility
    csv_fields = [
        "seed", "strategy", "status", "pieces", "cleared", "holds", "inputs_total",
        "max_stack_height", "cleared_at_100", "cleared_at_140", "cleared_at_161",
        "cpu_us", "wall_us", "move_wall_mean_us", "move_wall_p50_us", "move_wall_p95_us",
        "move_wall_p99_us", "move_wall_max_us", "slow_250ms_raw", "slow_250ms_io",
        "overtime_250ms_io_us", "paths_hash",
    ]
    csv_path = args.out_dir / "games_20000.csv.gz"
    with gzip.open(csv_path, "wt", newline="") as f:
        w = csv.DictWriter(f, fieldnames=csv_fields)
        w.writeheader()
        for seed in ordered_seeds:
            for strat in STRATEGIES:
                w.writerow({k: records_by_seed[seed][strat][k] for k in csv_fields})

    # 1. Per-strategy distribution & latency/cost summary
    per_strategy = {}
    for strat in STRATEGIES:
        rows = [records_by_seed[s][strat] for s in ordered_seeds]
        statuses = Counter(r["status"] for r in rows)
        fin = [r for r in rows if r["status"] == "finish"]
        pcs = sorted(r["pieces"] for r in fin)
        n = len(rows)
        total_moves = sum(r["pieces"] for r in rows)
        total_cpu_s = sum(r["cpu_us"] for r in rows) / 1e6
        total_wall_s = sum(r["wall_us"] for r in rows) / 1e6
        cpus = sorted(r["cpu_us"] / 1e6 for r in rows)
        p50s = sorted(r["move_wall_p50_us"] / 1e3 for r in rows)
        p95s = sorted(r["move_wall_p95_us"] / 1e3 for r in rows)
        p99s = sorted(r["move_wall_p99_us"] / 1e3 for r in rows)
        pmaxs = sorted(r["move_wall_max_us"] / 1e3 for r in rows)
        slow_raw = sum(r["slow_250ms_raw"] for r in rows)
        slow_io = sum(r["slow_250ms_io"] for r in rows)
        games_with_slow_io = sum(1 for r in rows if r["slow_250ms_io"] > 0)
        overtime_io_ms = sum(r["overtime_250ms_io_us"] for r in rows) / 1e3

        tails = {}
        for th in THRESHOLDS:
            k = sum(1 for r in fin if r["pieces"] <= th)
            lo, hi = clopper_pearson_ci(k, n)
            tails[f"le_{th}"] = {
                "count": k,
                "rate_pct": round(100.0 * k / n, 4),
                "ci95_pct": [round(100.0 * lo, 4), round(100.0 * hi, 4)],
                "upper95_pct_if_zero": round(100.0 * one_sided_upper_95(k, n), 4) if k == 0 else None,
            }

        best_games = sorted(fin, key=lambda r: (r["pieces"], int(r["seed"])))[:5]
        per_strategy[strat] = {
            "n_games": n,
            "statuses": dict(statuses),
            "completion_rate_pct": round(100.0 * len(fin) / n, 4),
            "pieces": {
                "mean": round(statistics.mean(pcs), 4),
                "std": round(statistics.stdev(pcs), 4),
                "se": round(statistics.stdev(pcs) / math.sqrt(len(pcs)), 4),
                "min": pcs[0],
                "p01": round(percentile(pcs, 0.01), 2),
                "p05": round(percentile(pcs, 0.05), 2),
                "p10": round(percentile(pcs, 0.10), 2),
                "p25": round(percentile(pcs, 0.25), 2),
                "p50": round(percentile(pcs, 0.50), 2),
                "p75": round(percentile(pcs, 0.75), 2),
                "p90": round(percentile(pcs, 0.90), 2),
                "p95": round(percentile(pcs, 0.95), 2),
                "p99": round(percentile(pcs, 0.99), 2),
                "max": pcs[-1],
                "iqr": round(percentile(pcs, 0.75) - percentile(pcs, 0.25), 2),
            },
            "tails": tails,
            "checkpoints": {
                "cleared_at_100_mean": round(statistics.mean(r["cleared_at_100"] for r in rows), 4),
                "cleared_at_140_mean": round(statistics.mean(r["cleared_at_140"] for r in rows), 4),
                "cleared_at_161_mean": round(statistics.mean(r["cleared_at_161"] for r in rows), 4),
                "holds_mean": round(statistics.mean(r["holds"] for r in rows), 3),
                "inputs_per_piece_mean": round(sum(r["inputs_total"] for r in rows) / total_moves, 3),
                "max_stack_height_mean": round(statistics.mean(r["max_stack_height"] for r in rows), 3),
                "max_stack_height_max": max(r["max_stack_height"] for r in rows),
            },
            "compute_and_latency": {
                "total_moves": total_moves,
                "total_cpu_hours": round(total_cpu_s / 3600.0, 4),
                "total_wall_hours": round(total_wall_s / 3600.0, 4),
                "cpu_s_per_game_mean": round(total_cpu_s / n, 4),
                "cpu_s_per_game_p50": round(percentile(cpus, 0.50), 4),
                "cpu_s_per_game_p95": round(percentile(cpus, 0.95), 4),
                "cpu_s_per_game_p99": round(percentile(cpus, 0.99), 4),
                "move_wall_mean_ms": round(sum(r["move_wall_mean_us"] * r["pieces"] for r in rows) / total_moves / 1e3, 3),
                "game_p50_median_ms": round(percentile(p50s, 0.50), 3),
                "game_p95_median_ms": round(percentile(p95s, 0.50), 3),
                "game_p99_median_ms": round(percentile(p99s, 0.50), 3),
                "game_p99_p95_ms": round(percentile(p99s, 0.95), 3),
                "move_wall_global_max_ms": round(pmaxs[-1], 3),
                "slow_250ms_raw_moves": slow_raw,
                "slow_250ms_raw_pct": round(100.0 * slow_raw / total_moves, 5),
                "slow_250ms_io_moves": slow_io,
                "slow_250ms_io_pct": round(100.0 * slow_io / total_moves, 5),
                "games_with_slow_250ms_io": games_with_slow_io,
                "overtime_250ms_io_ms_per_game": round(overtime_io_ms / n, 4),
            },
            "top_5_games": [
                {"seed": r["seed"], "pieces": r["pieces"], "paths_hash": r["paths_hash"]}
                for r in best_games
            ],
        }

    # 2. Pairwise paired comparisons (on seeds where both finished; also track if any topout)
    pairwise = {}
    for i in range(len(STRATEGIES)):
        for j in range(i + 1, len(STRATEGIES)):
            a, b = STRATEGIES[i], STRATEGIES[j]
            diffs = []
            a_wins = b_wins = ties = 0
            a_170, b_170 = [], []
            a_175, b_175 = [], []
            a_165, b_165 = [], []
            for s in ordered_seeds:
                ra, rb = records_by_seed[s][a], records_by_seed[s][b]
                pa = ra["pieces"] if ra["status"] == "finish" else 1000
                pb = rb["pieces"] if rb["status"] == "finish" else 1000
                if ra["status"] == "finish" and rb["status"] == "finish":
                    diffs.append(pa - pb)
                if pa < pb:
                    a_wins += 1
                elif pb < pa:
                    b_wins += 1
                else:
                    ties += 1
                a_165.append(ra["status"] == "finish" and ra["pieces"] <= 165)
                b_165.append(rb["status"] == "finish" and rb["pieces"] <= 165)
                a_170.append(ra["status"] == "finish" and ra["pieces"] <= 170)
                b_170.append(rb["status"] == "finish" and rb["pieces"] <= 170)
                a_175.append(ra["status"] == "finish" and ra["pieces"] <= 175)
                b_175.append(rb["status"] == "finish" and rb["pieces"] <= 175)

            mean_d = statistics.mean(diffs)
            ci_lo, ci_hi = paired_bootstrap_ci(diffs, resamples=10000, seed=1000 + i * 10 + j)
            w_res = wilcoxon_signed_rank(diffs)
            n_wl = a_wins + b_wins
            sign_z = (a_wins - b_wins) / math.sqrt(n_wl) if n_wl > 0 else 0.0
            pairwise[f"{a}_vs_{b}"] = {
                "n_both_finish": len(diffs),
                "mean_diff_a_minus_b": round(mean_d, 4),
                "bootstrap_ci95": [round(ci_lo, 4), round(ci_hi, 4)],
                "a_better_count": a_wins,
                "b_better_count": b_wins,
                "ties": ties,
                "a_win_rate_excl_ties_pct": round(100.0 * a_wins / n_wl, 3) if n_wl else 0.0,
                "sign_test_p": normal_two_sided_p(sign_z),
                "wilcoxon": w_res,
                "mcnemar_le_165": mcnemar_test(a_165, b_165),
                "mcnemar_le_170": mcnemar_test(a_170, b_170),
                "mcnemar_le_175": mcnemar_test(a_175, b_175),
            }

    # 3. Complementarity: correlations, Oracle best-of-4, best-of-2, tail overlap
    all_fin_seeds = [
        s for s in ordered_seeds
        if all(records_by_seed[s][st]["status"] == "finish" for st in STRATEGIES)
    ]
    vecs = {st: [float(records_by_seed[s][st]["pieces"]) for s in all_fin_seeds] for st in STRATEGIES}
    pearson_mat = {a: {b: round(pearson_r(vecs[a], vecs[b]), 4) for b in STRATEGIES} for a in STRATEGIES}
    spearman_mat = {a: {b: round(spearman_rho(vecs[a], vecs[b]), 4) for b in STRATEGIES} for a in STRATEGIES}

    oracle4 = sorted(min(records_by_seed[s][st]["pieces"] for st in STRATEGIES if records_by_seed[s][st]["status"] == "finish") for s in ordered_seeds)
    oracle4_tails = {}
    for th in THRESHOLDS:
        k = sum(1 for x in oracle4 if x <= th)
        lo, hi = clopper_pearson_ci(k, len(ordered_seeds))
        oracle4_tails[f"le_{th}"] = {
            "count": k,
            "rate_pct": round(100.0 * k / len(ordered_seeds), 4),
            "ci95_pct": [round(100.0 * lo, 4), round(100.0 * hi, 4)],
        }

    # Which strategy uniquely achieves the seed minimum (or ties for it)
    sole_winner_counts = Counter()
    tie_winner_counts = Counter()
    for s in ordered_seeds:
        best_p = min(records_by_seed[s][st]["pieces"] for st in STRATEGIES if records_by_seed[s][st]["status"] == "finish")
        winners = [st for st in STRATEGIES if records_by_seed[s][st]["status"] == "finish" and records_by_seed[s][st]["pieces"] == best_p]
        if len(winners) == 1:
            sole_winner_counts[winners[0]] += 1
        else:
            tie_winner_counts[",".join(winners)] += 1

    # Tail overlap at <= 170 and <= 175
    tail_overlap = {}
    for th in (165, 170, 175):
        hit_sets = {
            st: {s for s in ordered_seeds if records_by_seed[s][st]["status"] == "finish" and records_by_seed[s][st]["pieces"] <= th}
            for st in STRATEGIES
        }
        union_all = set().union(*hit_sets.values())
        exclusive = {
            st: len(hit_sets[st] - set().union(*(hit_sets[o] for o in STRATEGIES if o != st)))
            for st in STRATEGIES
        }
        tail_overlap[f"le_{th}"] = {
            "union_count": len(union_all),
            "per_strategy_count": {st: len(hit_sets[st]) for st in STRATEGIES},
            "exclusive_count": exclusive,
            "all_four_overlap": len(set.intersection(*hit_sets.values())),
        }

    # Best-of-2 pairs
    oracle2 = {}
    for i in range(len(STRATEGIES)):
        for j in range(i + 1, len(STRATEGIES)):
            a, b = STRATEGIES[i], STRATEGIES[j]
            mins = sorted(
                min(
                    records_by_seed[s][a]["pieces"] if records_by_seed[s][a]["status"] == "finish" else 1000,
                    records_by_seed[s][b]["pieces"] if records_by_seed[s][b]["status"] == "finish" else 1000,
                )
                for s in ordered_seeds
            )
            oracle2[f"{a}+{b}"] = {
                "mean": round(statistics.mean(mins), 4),
                "le_170": sum(1 for x in mins if x <= 170),
                "le_175": sum(1 for x in mins if x <= 175),
                "min": mins[0],
            }

    summary = {
        "draw_manifest": manifest,
        "total_seeds": len(ordered_seeds),
        "total_games": total_rows,
        "per_strategy": per_strategy,
        "pairwise": pairwise,
        "complementarity": {
            "n_all_four_finished": len(all_fin_seeds),
            "pearson_r": pearson_mat,
            "spearman_rho": spearman_mat,
            "sole_best_on_seed": dict(sole_winner_counts),
            "oracle_best_of_4": {
                "mean": round(statistics.mean(oracle4), 4),
                "std": round(statistics.stdev(oracle4), 4),
                "min": oracle4[0],
                "p01": round(percentile(oracle4, 0.01), 2),
                "p05": round(percentile(oracle4, 0.05), 2),
                "p10": round(percentile(oracle4, 0.10), 2),
                "p50": round(percentile(oracle4, 0.50), 2),
                "p90": round(percentile(oracle4, 0.90), 2),
                "max": oracle4[-1],
                "tails": oracle4_tails,
            },
            "oracle_best_of_2": oracle2,
            "tail_overlap": tail_overlap,
        },
        "csv_sha256": hashlib.sha256(csv_path.read_bytes()).hexdigest(),
    }

    summary_path = args.out_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")
    print(f"Wrote {summary_path} and {csv_path} ({total_rows} games)")


if __name__ == "__main__":
    main()
