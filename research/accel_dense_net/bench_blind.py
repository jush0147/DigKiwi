#!/usr/bin/env python3
"""Interleaved 4-thread paired blind benchmark comparing origin/main (base) vs accel."""
import argparse
import json
import math
import os
import random
import subprocess
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def draw_seeds(n: int, out_path: Path):
    used = set()
    for p in Path("/home/antigravity/jush0147/DigKiwi/research").rglob("*seed*.txt"):
        for line in p.read_text().splitlines():
            if line.strip().isdigit():
                used.add(line.strip())
    seeds = []
    seen = set()
    while len(seeds) < n:
        s = str(int.from_bytes(os.urandom(8), "little"))
        if int(s) > 10_000_000 and s not in used and s not in seen:
            seeds.append(s)
            seen.add(s)
    out_path.write_text("\n".join(seeds) + "\n")
    print(f"Drew {len(seeds)} fresh blind seeds -> {out_path}")


def run_game(binary: str, seed: str, threads: int = 4):
    t0 = time.perf_counter()
    out = subprocess.check_output(
        [
            binary,
            "--strategy", "wide_v2",
            "--samples", "4",
            "--threads", str(threads),
            "--leaf",
            "--trace",
            "--seed", seed,
        ],
        text=True,
    )
    wall_s = time.perf_counter() - t0
    lines = [l for l in out.splitlines() if l.strip()]
    summ = json.loads(lines[-1])
    lats = []
    decs = []
    for l in lines[:-1]:
        r = json.loads(l)
        lats.append(r["wall_us"])
        decs.append(r["decision"])
    return summ, wall_s, lats, decs


def boot_ci(vals, n_boot=10000, seed=20261224):
    rng = random.Random(seed)
    n = len(vals)
    means = []
    for _ in range(n_boot):
        s = 0.0
        for _ in range(n):
            s += vals[rng.randrange(n)]
        means.append(s / n)
    means.sort()
    return means[int(0.025 * n_boot)], means[int(0.975 * n_boot)]


def summarize_lat(lats):
    s = sorted(lats)
    n = len(s)
    mean_ms = sum(s) / n / 1000.0
    gt250 = sum(1 for x in s if x > 250_000)
    return {
        "locks": n,
        "mean_ms": round(mean_ms, 2),
        "pps": round(1000.0 / mean_ms, 3),
        "p50_ms": round(s[n // 2] / 1000.0, 2),
        "p95_ms": round(s[int(0.95 * n)] / 1000.0, 2),
        "p99_ms": round(s[min(n - 1, int(0.99 * n))] / 1000.0, 2),
        "max_ms": round(s[-1] / 1000.0, 2),
        "gt_250ms": gt250,
        "gt_250ms_pct": round(100.0 * gt250 / n, 2),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--draw-seeds", type=int, default=0)
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--analyze", action="store_true")
    ap.add_argument("--base-bin", default="/tmp/digkiwi_play_clean_main")
    ap.add_argument("--accel-bin", default="target/release/digkiwi-play")
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--end", type=int, default=16)
    args = ap.parse_args()

    seeds_path = BASE_DIR / "blind_seeds_16.txt"
    results_path = BASE_DIR / "blind_results.jsonl"

    if args.draw_seeds > 0:
        draw_seeds(args.draw_seeds, seeds_path)

    if args.run:
        seeds = [l.strip() for l in seeds_path.read_text().splitlines() if l.strip()]
        done = set()
        if results_path.exists():
            for line in results_path.read_text().splitlines():
                if line.strip():
                    done.add(json.loads(line)["seed"])
        with results_path.open("a") as f:
            for idx in range(args.start, args.end):
                seed = seeds[idx]
                if seed in done:
                    continue
                # Interleave AB / BA to cancel thermal drift
                if idx % 2 == 0:
                    sb, wb, lb, db = run_game(args.base_bin, seed, 4)
                    sa, wa, la, da = run_game(args.accel_bin, seed, 4)
                else:
                    sa, wa, la, da = run_game(args.accel_bin, seed, 4)
                    sb, wb, lb, db = run_game(args.base_bin, seed, 4)
                first_diff = next((k for k, (x, y) in enumerate(zip(db, da)) if x != y), None)
                if first_diff is None and len(db) != len(da):
                    first_diff = min(len(db), len(da))
                rec = {
                    "idx": idx,
                    "seed": seed,
                    "base_pieces": sb["pieces"],
                    "accel_pieces": sa["pieces"],
                    "piece_match": sb["pieces"] == sa["pieces"],
                    "lock_by_lock_identical": first_diff is None,
                    "first_diff_lock": first_diff,
                    "base_wall_s": round(wb, 3),
                    "accel_wall_s": round(wa, 3),
                    "base_lats": lb,
                    "accel_lats": la,
                }
                f.write(json.dumps(rec) + "\n")
                f.flush()
                pct = 100.0 * (wa - wb) / wb
                print(
                    f"[{idx+1}/{args.end}] seed={seed[:10]}.. pcs={sa['pieces']}/{sb['pieces']} "
                    f"exact={first_diff is None} wall={wa:.2f}s/{wb:.2f}s ({pct:+.1f}%)",
                    flush=True,
                )

    if args.analyze:
        seeds = [l.strip() for l in seeds_path.read_text().splitlines() if l.strip()]
        recs = [json.loads(l) for l in results_path.read_text().splitlines() if l.strip()]
        assert len(recs) == len(seeds), f"expected {len(seeds)}, got {len(recs)}"
        base_lats, accel_lats = [], []
        pct_diffs = []
        ms_diffs = []
        piece_diffs = []
        for r in recs:
            base_lats.extend(r["base_lats"])
            accel_lats.extend(r["accel_lats"])
            bm = sum(r["base_lats"]) / len(r["base_lats"]) / 1000.0
            am = sum(r["accel_lats"]) / len(r["accel_lats"]) / 1000.0
            pct_diffs.append(100.0 * (am - bm) / bm)
            ms_diffs.append(am - bm)
            piece_diffs.append(r["accel_pieces"] - r["base_pieces"])

        pct_ci = boot_ci(pct_diffs)
        ms_ci = boot_ci(ms_diffs)
        summary = {
            "n_seeds": len(recs),
            "piece_exact_matches": sum(1 for r in recs if r["piece_match"]),
            "lock_by_lock_exact_games": sum(1 for r in recs if r["lock_by_lock_identical"]),
            "base_mean_pieces": round(sum(r["base_pieces"] for r in recs) / len(recs), 4),
            "accel_mean_pieces": round(sum(r["accel_pieces"] for r in recs) / len(recs), 4),
            "piece_diff_mean": round(sum(piece_diffs) / len(recs), 4),
            "base_latency": summarize_lat(base_lats),
            "accel_latency": summarize_lat(accel_lats),
            "paired_ms_per_lock_diff": {
                "mean": round(sum(ms_diffs) / len(recs), 2),
                "ci95": [round(ms_ci[0], 2), round(ms_ci[1], 2)],
            },
            "paired_pct_wall_diff": {
                "mean": round(sum(pct_diffs) / len(recs), 2),
                "ci95": [round(pct_ci[0], 2), round(pct_ci[1], 2)],
            },
        }
        (BASE_DIR / "blind_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
        print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
