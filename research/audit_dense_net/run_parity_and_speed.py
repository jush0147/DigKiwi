#!/usr/bin/env python3
"""Independent runtime audit of research/opus/net-option (69f49329) vs #113 (58e545d0).
Tests:
  1. Reproduction of first N_CSV seeds from 58e545d0:research/dense_leaf/results/{dense,plain}-0.csv
  2. 1-thread vs 4-thread lock-by-lock determinism on 4 seeds
  3. Lock-by-lock parity with vs without the bound+1000 skip-lookup optimization (optional --exact-bin)
  4. Brand-new OS-random paired seeds (plain vs dense, 4 threads) for wall-clock PPS & latency tail
"""
import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path


def git_show(commit, path):
    return subprocess.check_output(["git", "show", f"{commit}:{path}"], text=True)


def run_game(binary, seed, leaf=True, threads=4, trace=False):
    cmd = [
        str(binary),
        "--strategy", "wide_v2",
        "--samples", "4",
        "--threads", str(threads),
        "--seed", str(seed),
    ]
    if leaf:
        cmd.append("--leaf")
    if trace:
        cmd.append("--trace")
    t0 = time.perf_counter()
    out = subprocess.check_output(cmd, text=True)
    wall_s = time.perf_counter() - t0
    lines = [l for l in out.splitlines() if l.strip()]
    summary = json.loads(lines[-1])
    decisions = []
    wall_us = []
    if trace:
        for l in lines[:-1]:
            rec = json.loads(l)
            decisions.append(rec["decision"])
            wall_us.append(rec["wall_us"])
    return summary, wall_s, decisions, wall_us


def summarize_latencies(wall_us_all):
    if not wall_us_all:
        return {}
    s = sorted(wall_us_all)
    n = len(s)
    mean_ms = (sum(s) / n) / 1000.0
    p50_ms = s[int(0.50 * n)] / 1000.0
    p95_ms = s[int(0.95 * n)] / 1000.0
    p99_ms = s[min(n - 1, int(0.99 * n))] / 1000.0
    max_ms = s[-1] / 1000.0
    gt250 = sum(1 for x in s if x > 250_000)
    return {
        "locks": n,
        "mean_ms": round(mean_ms, 2),
        "pps": round(1000.0 / mean_ms, 3),
        "p50_ms": round(p50_ms, 2),
        "p95_ms": round(p95_ms, 2),
        "p99_ms": round(p99_ms, 2),
        "max_ms": round(max_ms, 2),
        "gt_250ms": gt250,
        "gt_250ms_pct": round(100.0 * gt250 / n, 2),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bin", required=True)
    ap.add_argument("--exact-bin", default=None)
    ap.add_argument("--n-csv", type=int, default=8)
    ap.add_argument("--n-det", type=int, default=2)
    ap.add_argument("--n-exact", type=int, default=4)
    ap.add_argument("--n-fresh", type=int, default=0)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    commit = "58e545d017ec65533239d9bc12132cfe8214eff7"
    dense_csv = [l.strip().split(",") for l in git_show(commit, "research/dense_leaf/results/dense-0.csv").splitlines() if l.strip()]
    plain_csv = [l.strip().split(",") for l in git_show(commit, "research/dense_leaf/results/plain-0.csv").splitlines() if l.strip()]
    all_113_seeds = set(l.strip() for l in git_show(commit, "research/dense_leaf/seeds.txt").splitlines() if l.strip())

    report = {
        "binary": args.bin,
        "exact_binary": args.exact_bin,
        "csv_reproduction": [],
        "determinism_1v4": [],
        "skip_lookup_parity": [],
        "fresh_blind": {"seeds": [], "games": []},
    }

    # 1. CSV reproduction (first n_csv seeds)
    dense_match = 0
    plain_match = 0
    dense_lat_all = []
    plain_lat_all = []
    for i in range(args.n_csv):
        seed = dense_csv[i][0]
        exp_dense = int(dense_csv[i][1])
        exp_plain = int(plain_csv[i][1])
        assert plain_csv[i][0] == seed
        sd, wd, dec_d, lat_d = run_game(args.bin, seed, leaf=True, threads=4, trace=True)
        sp, wp, dec_p, lat_p = run_game(args.bin, seed, leaf=False, threads=4, trace=True)
        dense_lat_all.extend(lat_d)
        plain_lat_all.extend(lat_p)
        dm = (sd["pieces"] == exp_dense)
        pm = (sp["pieces"] == exp_plain)
        dense_match += int(dm)
        plain_match += int(pm)
        rec = {
            "idx": i,
            "seed": seed,
            "dense_got": sd["pieces"],
            "dense_csv": exp_dense,
            "dense_match": dm,
            "dense_wall_s": round(wd, 2),
            "plain_got": sp["pieces"],
            "plain_csv": exp_plain,
            "plain_match": pm,
            "plain_wall_s": round(wp, 2),
        }
        report["csv_reproduction"].append(rec)
        print(f"[CSV {i+1}/{args.n_csv}] seed={seed} dense={sd['pieces']}/{exp_dense} ({'OK' if dm else 'DIFF'}) plain={sp['pieces']}/{exp_plain} ({'OK' if pm else 'DIFF'}) wall_d={wd:.1f}s wall_p={wp:.1f}s", flush=True)

        # 2. Thread determinism (1 vs 4) on first n_det seeds
        if i < args.n_det:
            s1, w1, dec1, _ = run_game(args.bin, seed, leaf=True, threads=1, trace=True)
            exact_moves = (dec1 == dec_d)
            report["determinism_1v4"].append({
                "seed": seed,
                "pieces_1t": s1["pieces"],
                "pieces_4t": sd["pieces"],
                "lock_by_lock_identical": exact_moves,
                "wall_1t_s": round(w1, 2),
                "wall_4t_s": round(wd, 2),
                "speedup": round(w1 / wd, 2),
            })
            print(f"  [DET 1v4] seed={seed} identical={exact_moves} speedup={w1/wd:.2f}x", flush=True)

        # 3. Skip-lookup parity (with vs without bound+1000) on first n_exact seeds
        if args.exact_bin and i < args.n_exact:
            se, we, dece, late = run_game(args.exact_bin, seed, leaf=True, threads=4, trace=True)
            first_diff = None
            for k, (a, b) in enumerate(zip(dec_d, dece)):
                if a != b:
                    first_diff = k
                    break
            if first_diff is None and len(dec_d) != len(dece):
                first_diff = min(len(dec_d), len(dece))
            report["skip_lookup_parity"].append({
                "seed": seed,
                "net_option_pieces": sd["pieces"],
                "exact_pieces": se["pieces"],
                "csv_pieces": exp_dense,
                "lock_by_lock_identical": (first_diff is None),
                "first_diff_lock": first_diff,
                "net_option_wall_s": round(wd, 2),
                "exact_wall_s": round(we, 2),
            })
            print(f"  [SKIP-LOOKUP] seed={seed} net_opt={sd['pieces']} exact={se['pieces']} csv={exp_dense} first_diff={first_diff}", flush=True)

    report["csv_summary"] = {
        "n": args.n_csv,
        "dense_exact_match": dense_match,
        "plain_exact_match": plain_match,
        "dense_latency_4t": summarize_latencies(dense_lat_all),
        "plain_latency_4t": summarize_latencies(plain_lat_all),
    }

    # 4. Brand-new OS-random seeds
    if args.n_fresh > 0:
        fresh_seeds = []
        while len(fresh_seeds) < args.n_fresh:
            s = str(int.from_bytes(os.urandom(8), "little"))
            if s not in all_113_seeds and s not in fresh_seeds and int(s) > 10_000_000:
                fresh_seeds.append(s)
        report["fresh_blind"]["seeds"] = fresh_seeds
        f_dense_lat, f_plain_lat = [], []
        diffs = []
        for i, seed in enumerate(fresh_seeds):
            sd, wd, _, lat_d = run_game(args.bin, seed, leaf=True, threads=4, trace=True)
            sp, wp, _, lat_p = run_game(args.bin, seed, leaf=False, threads=4, trace=True)
            f_dense_lat.extend(lat_d)
            f_plain_lat.extend(lat_p)
            d = sd["pieces"] - sp["pieces"]
            diffs.append(d)
            report["fresh_blind"]["games"].append({
                "seed": seed,
                "dense_pieces": sd["pieces"],
                "plain_pieces": sp["pieces"],
                "diff": d,
                "dense_wall_s": round(wd, 2),
                "plain_wall_s": round(wp, 2),
            })
            print(f"[FRESH {i+1}/{args.n_fresh}] seed={seed} dense={sd['pieces']} plain={sp['pieces']} diff={d:+d} wall_d={wd:.1f}s", flush=True)

        n = len(diffs)
        mean_d = sum(g["dense_pieces"] for g in report["fresh_blind"]["games"]) / n
        mean_p = sum(g["plain_pieces"] for g in report["fresh_blind"]["games"]) / n
        mean_diff = sum(diffs) / n
        sd_diff = (sum((x - mean_diff) ** 2 for x in diffs) / max(1, n - 1)) ** 0.5
        report["fresh_blind"]["summary"] = {
            "n": n,
            "dense_mean": round(mean_d, 3),
            "plain_mean": round(mean_p, 3),
            "diff_mean": round(mean_diff, 3),
            "diff_se": round(sd_diff / (n ** 0.5), 3),
            "dense_wins": sum(1 for x in diffs if x < 0),
            "ties": sum(1 for x in diffs if x == 0),
            "plain_wins": sum(1 for x in diffs if x > 0),
            "dense_latency_4t": summarize_latencies(f_dense_lat),
            "plain_latency_4t": summarize_latencies(f_plain_lat),
        }

    Path(args.out).write_text(json.dumps(report, indent=2) + "\n")
    print("WROTE:", args.out)


if __name__ == "__main__":
    main()
