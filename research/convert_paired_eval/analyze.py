#!/usr/bin/env python3
"""Frozen statistical analysis for the 5,000-seed 3-policy paired blind test.

Pure Python standard library (zero external dependencies).
Computes:
  - Per-policy distributions, quantiles, skewness, CVaR (best 1%/5%/10%), completion rate
  - Piece thresholds (<=161, <=165, <=170, <=175) & digs_at_161 thresholds (>=90, >=92, >=94, >=96)
  - Paired comparisons: t-test, Wilcoxon signed-rank, exact two-sided McNemar, 10,000-rep bootstrap 95% CIs
  - Distribution shift vs genuine tail-shape decomposition (QTE, tail-minus-median contrast,
    location-shifted tail rates, CVaR-minus-mean excess, SD/skewness contrasts)
  - Finite-session extreme-score potential (exact E[min of K games] and P(hit in K games))
  - CPU cost & Convert switch diagnostics
"""
from __future__ import annotations

import argparse
import csv
import gzip
import json
import math
import random
import statistics
from pathlib import Path

ARMS = ("wide_v0", "wide_v2", "convert")
PAIRS = (("wide_v2", "wide_v0"), ("convert", "wide_v2"), ("convert", "wide_v0"))
PIECE_THRESHOLDS = (161, 165, 170, 175)
DIG_THRESHOLDS = (90, 92, 94, 96)
QUANTILES = (1, 5, 10, 25, 50, 75, 90, 95, 99)
SESSION_KS = (50, 100, 500, 1000, 5000)


def normal_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def two_sided_normal_p(z: float) -> float:
    return 2.0 * (1.0 - normal_cdf(abs(z)))


def exact_mcnemar_p(b: int, c: int) -> float:
    """Exact two-sided McNemar p-value from discordant counts b (only B) and c (only A)."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    # Sum binomial probabilities P(X <= k) for X ~ Bin(n, 0.5), then multiply by 2 (capped at 1)
    total = 0.0
    log_half = -n * math.log(2.0)
    for i in range(k + 1):
        log_p = math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1) + log_half
        total += math.exp(log_p)
    return min(1.0, 2.0 * total)


def wilson_ci(k: int, n: int, z: float = 1.959963984540054) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2.0 * n)) / denom
    half = (z / denom) * math.sqrt((p * (1.0 - p) + z * z / (4.0 * n)) / n)
    return (max(0.0, center - half), min(1.0, center + half))


def one_sided_upper95_zero(n: int) -> float:
    return 1.0 - (0.05 ** (1.0 / n))


def quantile_sorted(xs: list[float], pct: float) -> float:
    if not xs:
        return 0.0
    pos = (len(xs) - 1) * (pct / 100.0)
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return float(xs[lo])
    return xs[lo] + (xs[hi] - xs[lo]) * (pos - lo)


def skewness(xs: list[float]) -> float:
    n = len(xs)
    if n < 3:
        return 0.0
    m = sum(xs) / n
    diffs = [x - m for x in xs]
    v = sum(d * d for d in diffs) / n
    if v <= 0.0:
        return 0.0
    sd = math.sqrt(v)
    return (sum(d * d * d for d in diffs) / n) / (sd ** 3)


def cvar_low(xs_sorted: list[float], frac: float) -> float:
    k = max(1, int(round(len(xs_sorted) * frac)))
    return sum(xs_sorted[:k]) / k


def cvar_high(xs_sorted: list[float], frac: float) -> float:
    k = max(1, int(round(len(xs_sorted) * frac)))
    return sum(xs_sorted[-k:]) / k


def paired_t_and_wilcoxon(diffs: list[float]) -> dict:
    n = len(diffs)
    mean_d = sum(diffs) / n
    var_d = sum((d - mean_d) ** 2 for d in diffs) / (n - 1)
    se = math.sqrt(var_d / n) if var_d > 0 else 0.0
    t_stat = mean_d / se if se > 0 else 0.0
    p_t = two_sided_normal_p(t_stat)

    # Wilcoxon signed-rank on nonzero diffs with tie handling
    nz = [(abs(d), 1 if d > 0 else -1) for d in diffs if d != 0]
    m = len(nz)
    if m == 0:
        w_z, p_w = 0.0, 1.0
    else:
        nz.sort(key=lambda x: x[0])
        w_pos = 0.0
        tie_corr = 0.0
        i = 0
        while i < m:
            j = i
            while j < m and nz[j][0] == nz[i][0]:
                j += 1
            t_size = j - i
            avg_rank = 0.5 * (i + 1 + j)
            for k in range(i, j):
                if nz[k][1] > 0:
                    w_pos += avg_rank
            if t_size > 1:
                tie_corr += t_size * (t_size * t_size - 1)
            i = j
        mu_w = m * (m + 1) / 4.0
        var_w = (m * (m + 1) * (2 * m + 1) - tie_corr / 2.0) / 24.0
        w_z = (w_pos - mu_w) / math.sqrt(var_w) if var_w > 0 else 0.0
        p_w = two_sided_normal_p(w_z)

    return {
        "mean_diff": mean_d,
        "se": se,
        "t_stat": t_stat,
        "p_t_approx": p_t,
        "wilcoxon_n_nonzero": m,
        "wilcoxon_z": w_z,
        "p_wilcoxon": p_w,
    }


def bootstrap_ci_1d(vals: list[float], n_boot: int, rng: random.Random) -> tuple[float, float]:
    n = len(vals)
    means = []
    for _ in range(n_boot):
        s = 0.0
        for _ in range(n):
            s += vals[rng.randrange(n)]
        means.append(s / n)
    means.sort()
    return (quantile_sorted(means, 2.5), quantile_sorted(means, 97.5))


def bootstrap_paired_shape(
    a_vals: list[float], b_vals: list[float], n_boot: int, rng: random.Random
) -> dict:
    """Paired bootstrap for quantiles, CVaR, tail-minus-median shape contrast, and SD/skewness."""
    n = len(a_vals)
    q_samples = {p: [] for p in QUANTILES}
    q05_minus_q50 = []
    q01_minus_q50 = []
    cvar05_minus_mean = []
    cvar01_minus_mean = []
    sd_diff = []
    skew_diff = []

    for _ in range(n_boot):
        idxs = [rng.randrange(n) for _ in range(n)]
        sa = sorted(a_vals[i] for i in idxs)
        sb = sorted(b_vals[i] for i in idxs)
        ma = sum(sa) / n
        mb = sum(sb) / n
        q50_d = quantile_sorted(sb, 50) - quantile_sorted(sa, 50)
        for p in QUANTILES:
            q_samples[p].append(quantile_sorted(sb, p) - quantile_sorted(sa, p))
        q05_minus_q50.append((quantile_sorted(sb, 5) - quantile_sorted(sa, 5)) - q50_d)
        q01_minus_q50.append((quantile_sorted(sb, 1) - quantile_sorted(sa, 1)) - q50_d)
        cvar05_minus_mean.append((cvar_low(sb, 0.05) - cvar_low(sa, 0.05)) - (mb - ma))
        cvar01_minus_mean.append((cvar_low(sb, 0.01) - cvar_low(sa, 0.01)) - (mb - ma))
        sda = math.sqrt(sum((x - ma) ** 2 for x in sa) / (n - 1))
        sdb = math.sqrt(sum((x - mb) ** 2 for x in sb) / (n - 1))
        sd_diff.append(sdb - sda)
        skew_diff.append(skewness(sb) - skewness(sa))

    def ci(arr: list[float]) -> list[float]:
        arr.sort()
        return [round(quantile_sorted(arr, 2.5), 4), round(quantile_sorted(arr, 97.5), 4)]

    return {
        "qte_ci95": {str(p): ci(q_samples[p]) for p in QUANTILES},
        "q05_minus_q50_ci95": ci(q05_minus_q50),
        "q01_minus_q50_ci95": ci(q01_minus_q50),
        "cvar05_minus_mean_ci95": ci(cvar05_minus_mean),
        "cvar01_minus_mean_ci95": ci(cvar01_minus_mean),
        "sd_diff_ci95": ci(sd_diff),
        "skew_diff_ci95": ci(skew_diff),
    }


def expected_min_of_k(pieces_list: list[int], k: int) -> float:
    """Exact E[min_{1..K} X_i] for empirical discrete distribution on integer pieces."""
    n = len(pieces_list)
    lo = min(pieces_list)
    hi = max(pieces_list)
    # Count frequencies
    counts: dict[int, int] = {}
    for x in pieces_list:
        counts[x] = counts.get(x, 0) + 1
    # E[min] = lo + sum_{x = lo+1}^{hi} P(X >= x)^k
    ge = n
    exp_val = float(lo)
    for x in range(lo, hi):
        ge -= counts.get(x, 0)
        if ge <= 0:
            break
        exp_val += (ge / n) ** k
    return exp_val


def load_shards(shards_dir: Path, draw_path: Path) -> tuple[list[int], dict[tuple[int, str], dict]]:
    import sys

    sys.path.insert(0, str(draw_path.parent))
    from generate_seeds import derive_seeds  # noqa: E402

    manifest = json.loads(draw_path.read_text())
    seeds = derive_seeds(manifest["key"], manifest["total_seeds"])
    seed_set = set(seeds)
    rows: dict[tuple[int, str], dict] = {}
    for p in sorted(shards_dir.glob("shard_*.jsonl.gz")):
        with gzip.open(p, "rt") as f:
            for line in f:
                r = json.loads(line)
                s = int(r["seed"])
                a = r["strategy"]
                assert s in seed_set and a in ARMS, f"unexpected row ({s}, {a})"
                key = (s, a)
                assert key not in rows, f"duplicate row {key}"
                rows[key] = r
    expected = len(seeds) * len(ARMS)
    assert len(rows) == expected, f"expected {expected} rows, got {len(rows)}"
    return seeds, rows


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--draw", type=Path, required=True)
    parser.add_argument("--shards-dir", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--boot", type=int, default=2000)
    args = parser.parse_args()

    seeds, rows = load_shards(args.shards_dir, args.draw)
    n = len(seeds)
    args.out_dir.mkdir(parents=True, exist_ok=True)

    # Export merged CSV.gz in canonical draw order
    fieldnames = [
        "seed", "strategy", "status", "pieces", "cleared",
        "digs_at_100", "digs_at_140", "digs_at_161",
        "holds", "inputs_total", "max_stack_height",
        "convert_evals", "convert_switches",
        "cpu_us", "wall_us",
        "move_p50_us", "move_p95_us", "move_p99_us", "move_max_us",
        "slow_250ms_raw", "paths_hash",
    ]
    csv_path = args.out_dir / "games_15000.csv.gz"
    with gzip.open(csv_path, "wt", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for s in seeds:
            for a in ARMS:
                w.writerow({k: rows[(s, a)][k] for k in fieldnames})

    # Per-arm summary
    arm_summary = {}
    arm_pieces = {}
    arm_digs161 = {}
    for a in ARMS:
        recs = [rows[(s, a)] for s in seeds]
        finishes = [r for r in recs if r["status"] == "finish"]
        pieces = [r["pieces"] for r in recs]
        fin_pieces = [r["pieces"] for r in finishes]
        fin_sorted = sorted(fin_pieces)
        digs161 = [r["digs_at_161"] for r in recs]
        digs_sorted = sorted(digs161)
        arm_pieces[a] = pieces
        arm_digs161[a] = digs161

        piece_hits = {}
        for thr in PIECE_THRESHOLDS:
            c = sum(1 for r in recs if r["status"] == "finish" and r["pieces"] <= thr)
            lo, hi = wilson_ci(c, n)
            piece_hits[f"le{thr}"] = {
                "count": c,
                "rate": c / n,
                "wilson_ci95": [round(lo, 6), round(hi, 6)],
                "upper95_if_zero": round(one_sided_upper95_zero(n), 6) if c == 0 else None,
            }

        dig_hits = {}
        for thr in DIG_THRESHOLDS:
            c = sum(1 for d in digs161 if d >= thr)
            lo, hi = wilson_ci(c, n)
            dig_hits[f"ge{thr}"] = {
                "count": c,
                "rate": c / n,
                "wilson_ci95": [round(lo, 6), round(hi, 6)],
            }

        finite_sessions = {}
        for k in SESSION_KS:
            hit_probs = {}
            for thr in PIECE_THRESHOLDS:
                c = piece_hits[f"le{thr}"]["count"]
                p = c / n
                if c > 0:
                    hit_probs[f"le{thr}"] = round(1.0 - (1.0 - p) ** k, 6)
                else:
                    p_up = one_sided_upper95_zero(n)
                    hit_probs[f"le{thr}_upper95"] = round(1.0 - (1.0 - p_up) ** k, 6)
            finite_sessions[str(k)] = {
                "expected_best_pieces": round(expected_min_of_k(fin_pieces, k), 3) if fin_pieces else None,
                "hit_probs": hit_probs,
            }

        cpus = [r["cpu_us"] / 1e6 for r in recs]
        arm_summary[a] = {
            "n": n,
            "finish_count": len(finishes),
            "finish_rate": len(finishes) / n,
            "topout_count": sum(1 for r in recs if r["status"] == "topout"),
            "pieces_mean": round(statistics.mean(fin_pieces), 4),
            "pieces_sd": round(statistics.stdev(fin_pieces), 4),
            "pieces_skewness": round(skewness([float(x) for x in fin_pieces]), 4),
            "pieces_min": min(fin_pieces),
            "pieces_max": max(fin_pieces),
            "pieces_quantiles": {str(p): round(quantile_sorted([float(x) for x in fin_sorted], p), 2) for p in QUANTILES},
            "pieces_cvar_best1pct": round(cvar_low([float(x) for x in fin_sorted], 0.01), 4),
            "pieces_cvar_best5pct": round(cvar_low([float(x) for x in fin_sorted], 0.05), 4),
            "pieces_cvar_best10pct": round(cvar_low([float(x) for x in fin_sorted], 0.10), 4),
            "piece_thresholds": piece_hits,
            "digs_at_161_mean": round(statistics.mean(digs161), 4),
            "digs_at_161_sd": round(statistics.stdev(digs161), 4),
            "digs_at_161_skewness": round(skewness([float(x) for x in digs161]), 4),
            "digs_at_161_quantiles": {str(p): round(quantile_sorted([float(x) for x in digs_sorted], p), 2) for p in QUANTILES},
            "digs_at_161_cvar_top5pct": round(cvar_high([float(x) for x in digs_sorted], 0.05), 4),
            "digs_at_161_thresholds": dig_hits,
            "cpu_s_mean": round(statistics.mean(cpus), 4),
            "cpu_s_total": round(sum(cpus), 2),
            "move_p50_ms_median": round(statistics.median(r["move_p50_us"] for r in recs) / 1000.0, 3),
            "move_p95_ms_median": round(statistics.median(r["move_p95_us"] for r in recs) / 1000.0, 3),
            "move_p99_ms_median": round(statistics.median(r["move_p99_us"] for r in recs) / 1000.0, 3),
            "move_max_ms_max": round(max(r["move_max_us"] for r in recs) / 1000.0, 3),
            "slow_250ms_total": sum(r["slow_250ms_raw"] for r in recs),
            "convert_evals_mean": round(statistics.mean(r["convert_evals"] for r in recs), 3),
            "convert_switches_mean": round(statistics.mean(r["convert_switches"] for r in recs), 3),
            "convert_games_with_switch": sum(1 for r in recs if r["convert_switches"] > 0),
            "finite_sessions": finite_sessions,
        }

    # Pairwise comparisons
    rng = random.Random(20261219)
    paired_summary = {}
    for b_name, a_name in PAIRS:
        key = f"{b_name}_minus_{a_name}"
        pa = [float(rows[(s, a_name)]["pieces"]) for s in seeds]
        pb = [float(rows[(s, b_name)]["pieces"]) for s in seeds]
        da = [float(rows[(s, a_name)]["digs_at_161"]) for s in seeds]
        db = [float(rows[(s, b_name)]["digs_at_161"]) for s in seeds]

        p_diffs = [y - x for x, y in zip(pa, pb)]
        d_diffs = [y - x for x, y in zip(da, db)]

        p_stats = paired_t_and_wilcoxon(p_diffs)
        p_ci = bootstrap_ci_1d(p_diffs, args.boot, rng)
        d_stats = paired_t_and_wilcoxon(d_diffs)
        d_ci = bootstrap_ci_1d(d_diffs, args.boot, rng)

        wins_b = sum(1 for d in p_diffs if d < 0)  # fewer pieces = better
        ties = sum(1 for d in p_diffs if d == 0)
        wins_a = sum(1 for d in p_diffs if d > 0)
        path_div = sum(1 for s in seeds if rows[(s, a_name)]["paths_hash"] != rows[(s, b_name)]["paths_hash"])

        # Binary threshold McNemar tests
        bin_piece = {}
        for thr in PIECE_THRESHOLDS:
            ha = [rows[(s, a_name)]["status"] == "finish" and rows[(s, a_name)]["pieces"] <= thr for s in seeds]
            hb = [rows[(s, b_name)]["status"] == "finish" and rows[(s, b_name)]["pieces"] <= thr for s in seeds]
            both = sum(1 for x, y in zip(ha, hb) if x and y)
            only_b = sum(1 for x, y in zip(ha, hb) if not x and y)
            only_a = sum(1 for x, y in zip(ha, hb) if x and not y)
            neither = n - both - only_b - only_a
            b_diffs = [float(int(y) - int(x)) for x, y in zip(ha, hb)]
            ci = bootstrap_ci_1d(b_diffs, args.boot, rng)
            bin_piece[f"le{thr}"] = {
                "both": both,
                "only_b": only_b,
                "only_a": only_a,
                "neither": neither,
                "rate_diff_pp": round((only_b - only_a) * 100.0 / n, 4),
                "ci95_pp": [round(ci[0] * 100.0, 4), round(ci[1] * 100.0, 4)],
                "mcnemar_exact_p": round(exact_mcnemar_p(only_b, only_a), 6),
            }

        bin_digs = {}
        for thr in DIG_THRESHOLDS:
            ha = [rows[(s, a_name)]["digs_at_161"] >= thr for s in seeds]
            hb = [rows[(s, b_name)]["digs_at_161"] >= thr for s in seeds]
            both = sum(1 for x, y in zip(ha, hb) if x and y)
            only_b = sum(1 for x, y in zip(ha, hb) if not x and y)
            only_a = sum(1 for x, y in zip(ha, hb) if x and not y)
            neither = n - both - only_b - only_a
            b_diffs = [float(int(y) - int(x)) for x, y in zip(ha, hb)]
            ci = bootstrap_ci_1d(b_diffs, args.boot, rng)
            bin_digs[f"ge{thr}"] = {
                "both": both,
                "only_b": only_b,
                "only_a": only_a,
                "neither": neither,
                "rate_diff_pp": round((only_b - only_a) * 100.0 / n, 4),
                "ci95_pp": [round(ci[0] * 100.0, 4), round(ci[1] * 100.0, 4)],
                "mcnemar_exact_p": round(exact_mcnemar_p(only_b, only_a), 6),
            }

        # Shift vs tail-shape decomposition on pieces
        sa = sorted(pa)
        sb = sorted(pb)
        mean_shift = p_stats["mean_diff"]
        qte = {str(p): round(quantile_sorted(sb, p) - quantile_sorted(sa, p), 3) for p in QUANTILES}
        q05_minus_q50 = (quantile_sorted(sb, 5) - quantile_sorted(sa, 5)) - (quantile_sorted(sb, 50) - quantile_sorted(sa, 50))
        q01_minus_q50 = (quantile_sorted(sb, 1) - quantile_sorted(sa, 1)) - (quantile_sorted(sb, 50) - quantile_sorted(sa, 50))
        cvar05_minus_mean = (cvar_low(sb, 0.05) - cvar_low(sa, 0.05)) - mean_shift
        cvar01_minus_mean = (cvar_low(sb, 0.01) - cvar_low(sa, 0.01)) - mean_shift

        # Location-shifted tail rates: shift B by -mean_shift so mean(B_adj) == mean(A)
        pb_adj = [x - mean_shift for x in pb]
        shifted_tail = {}
        for thr in (165, 170, 175):
            ra = sum(1 for x in pa if x <= thr) / n
            rb_adj = sum(1 for x in pb_adj if x <= thr) / n
            shifted_tail[f"le{thr}_shifted_diff_pp"] = round((rb_adj - ra) * 100.0, 4)

        shape_boot = bootstrap_paired_shape(pa, pb, args.boot, rng)

        cpu_a = sum(rows[(s, a_name)]["cpu_us"] for s in seeds)
        cpu_b = sum(rows[(s, b_name)]["cpu_us"] for s in seeds)

        paired_summary[key] = {
            "pieces": {
                **{k: round(v, 6) if isinstance(v, float) else v for k, v in p_stats.items()},
                "boot_ci95": [round(p_ci[0], 4), round(p_ci[1], 4)],
                "b_better_ties_a_better": [wins_b, ties, wins_a],
                "path_diverged_games": path_div,
            },
            "digs_at_161": {
                **{k: round(v, 6) if isinstance(v, float) else v for k, v in d_stats.items()},
                "boot_ci95": [round(d_ci[0], 4), round(d_ci[1], 4)],
            },
            "piece_thresholds": bin_piece,
            "digs_at_161_thresholds": bin_digs,
            "tail_shape_vs_shift": {
                "mean_shift_pieces": round(mean_shift, 4),
                "qte_pieces": qte,
                "q05_minus_q50": round(q05_minus_q50, 4),
                "q01_minus_q50": round(q01_minus_q50, 4),
                "cvar05_minus_mean": round(cvar05_minus_mean, 4),
                "cvar01_minus_mean": round(cvar01_minus_mean, 4),
                "sd_diff": round(statistics.stdev(pb) - statistics.stdev(pa), 4),
                "skew_diff": round(skewness(pb) - skewness(pa), 4),
                "location_shifted_tail_rates": shifted_tail,
                **shape_boot,
            },
            "cpu_ratio_b_over_a": round(cpu_b / cpu_a, 4),
        }

    summary = {
        "n_seeds": n,
        "total_games": n * len(ARMS),
        "arms": arm_summary,
        "paired": paired_summary,
    }
    out_json = args.out_dir / "summary.json"
    out_json.write_text(json.dumps(summary, indent=2) + "\n")
    print(f"Wrote {csv_path} and {out_json}")


if __name__ == "__main__":
    main()
