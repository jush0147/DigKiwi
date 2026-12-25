#!/usr/bin/env python3
"""Frozen blind benchmark runner & analyzer for capped paired-SE adaptive worlds (Neon)."""
import argparse
import concurrent.futures
import json
import math
import os
import random
import subprocess
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
ARMS = {
    "fixed_48": [],
    "adapt_48": ["--adaptive", "48", "--z", "2500", "--tol", "15"],
    "adapt_96": ["--adaptive", "96", "--z", "2500", "--tol", "15"],
}
ARM_NAMES = ("fixed_48", "adapt_48", "adapt_96")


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


def run_one(binary: str, seed: str, arm: str, threads: int, trace: bool):
    cmd = [
        binary,
        "--strategy", "wide_v2",
        "--samples", "4",
        "--threads", str(threads),
        "--leaf",
        "--seed", seed,
    ] + ARMS[arm]
    if trace:
        cmd.append("--trace")
    t0 = time.perf_counter()
    out = subprocess.check_output(cmd, text=True)
    wall_s = time.perf_counter() - t0
    lines = [l for l in out.splitlines() if l.strip()]
    summ = json.loads(lines[-1])
    rec = {
        "seed": seed,
        "arm": arm,
        "threads": threads,
        "status": summ["status"],
        "pieces": summ["pieces"],
        "wall_s": round(wall_s, 3),
    }
    if trace:
        recs = [json.loads(l) for l in lines[:-1]]
        rec["lats"] = [r["wall_us"] for r in recs]
        rec["worlds"] = [r["worlds"] for r in recs]
    return rec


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


def summarize_lat(lats, worlds):
    s = sorted(lats)
    n = len(s)
    mean_ms = sum(s) / n / 1000.0
    gt250 = sum(1 for x in s if x > 250_000)
    return {
        "locks": n,
        "mean_worlds": round(sum(worlds) / len(worlds), 2),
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
    ap.add_argument("--run-latency", action="store_true")
    ap.add_argument("--run-strength", action="store_true")
    ap.add_argument("--analyze", action="store_true")
    ap.add_argument("--bin", default="target/release/digkiwi-play")
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--end", type=int, default=16)
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()

    seeds_path = BASE_DIR / "blind_seeds_64.txt"
    lat_path = BASE_DIR / "latency_16.jsonl"
    str_path = BASE_DIR / "strength_64.jsonl"

    if args.draw_seeds > 0:
        draw_seeds(args.draw_seeds, seeds_path)

    if args.run_latency:
        seeds = [l.strip() for l in seeds_path.read_text().splitlines() if l.strip()]
        done = set()
        if lat_path.exists():
            for line in lat_path.read_text().splitlines():
                if line.strip():
                    r = json.loads(line)
                    done.add((r["seed"], r["arm"]))
        with lat_path.open("a") as f:
            for idx in range(args.start, args.end):
                seed = seeds[idx]
                order = [ARM_NAMES[(idx + k) % 3] for k in range(3)]
                row_msg = []
                for arm in order:
                    if (seed, arm) in done:
                        continue
                    rec = run_one(args.bin, seed, arm, threads=4, trace=True)
                    f.write(json.dumps(rec) + "\n")
                    f.flush()
                    mw = sum(rec["worlds"]) / len(rec["worlds"])
                    row_msg.append(f"{arm}={rec['pieces']}p/{rec['wall_s']:.1f}s({mw:.1f}w)")
                if row_msg:
                    print(f"[LAT {idx+1}/{args.end}] seed={seed[:10]}.. " + " | ".join(row_msg), flush=True)

    if args.run_strength:
        seeds = [l.strip() for l in seeds_path.read_text().splitlines() if l.strip()]
        done = set()
        # Reuse pieces from latency_16.jsonl for seeds 0..16!
        for p in (lat_path, str_path):
            if p.exists():
                for line in p.read_text().splitlines():
                    if line.strip():
                        r = json.loads(line)
                        done.add((r["seed"], r["arm"]))
        jobs = [(seeds[i], arm) for i in range(args.start, args.end) for arm in ARM_NAMES if (seeds[i], arm) not in done]
        print(f"Strength shard [{args.start}:{args.end}]: {len(jobs)} jobs to run ({len(done)} already done)", flush=True)
        if jobs:
            with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as ex, str_path.open("a") as f:
                futs = {ex.submit(run_one, args.bin, s, a, 1, False): (s, a) for s, a in jobs}
                k = 0
                for fut in concurrent.futures.as_completed(futs):
                    rec = fut.result()
                    f.write(json.dumps(rec) + "\n")
                    f.flush()
                    k += 1
                    if k % 12 == 0 or k == len(jobs):
                        print(f"  progress: {k}/{len(jobs)} (last: {rec['arm']}={rec['pieces']}p {rec['wall_s']:.1f}s)", flush=True)

    if args.analyze:
        seeds = [l.strip() for l in seeds_path.read_text().splitlines() if l.strip()]
        summary = {"latency_16": {}, "strength_64": {}}

        # Part A: 4-thread latency on seeds[0..16]
        if lat_path.exists():
            lat_by = {}
            for line in lat_path.read_text().splitlines():
                if line.strip():
                    r = json.loads(line)
                    lat_by[(r["seed"], r["arm"])] = r
            s16 = seeds[:16]
            if all((s, a) in lat_by for s in s16 for a in ARM_NAMES):
                arms_lat = {}
                for a in ARM_NAMES:
                    all_l, all_w = [], []
                    for s in s16:
                        all_l.extend(lat_by[(s, a)]["lats"])
                        all_w.extend(lat_by[(s, a)]["worlds"])
                    arms_lat[a] = summarize_lat(all_l, all_w)
                summary["latency_16"]["arms"] = arms_lat
                comps = {}
                for a in ("adapt_48", "adapt_96"):
                    pcts, mss = [], []
                    for s in s16:
                        bm = sum(lat_by[(s, "fixed_48")]["lats"]) / len(lat_by[(s, "fixed_48")]["lats"]) / 1000.0
                        am = sum(lat_by[(s, a)]["lats"]) / len(lat_by[(s, a)]["lats"]) / 1000.0
                        pcts.append(100.0 * (am - bm) / bm)
                        mss.append(am - bm)
                    pci = boot_ci(pcts)
                    mci = boot_ci(mss)
                    comps[f"{a}_vs_fixed_48"] = {
                        "ms_diff_mean": round(sum(mss) / len(mss), 2),
                        "ms_diff_ci95": [round(mci[0], 2), round(mci[1], 2)],
                        "pct_diff_mean": round(sum(pcts) / len(pcts), 2),
                        "pct_diff_ci95": [round(pci[0], 2), round(pci[1], 2)],
                    }
                summary["latency_16"]["comparisons"] = comps

        # Part B: 64-seed paired strength
        str_by = {}
        for p in (lat_path, str_path):
            if p.exists():
                for line in p.read_text().splitlines():
                    if line.strip():
                        r = json.loads(line)
                        str_by[(r["seed"], r["arm"])] = r
        done_seeds = [s for s in seeds if all((s, a) in str_by for a in ARM_NAMES)]
        summary["strength_64"]["n_seeds"] = len(done_seeds)
        if done_seeds:
            arms_s = {}
            for a in ARM_NAMES:
                pcs = [str_by[(s, a)]["pieces"] for s in done_seeds]
                m = sum(pcs) / len(pcs)
                sd = math.sqrt(sum((x - m) ** 2 for x in pcs) / max(1, len(pcs) - 1))
                arms_s[a] = {
                    "games": len(pcs),
                    "topouts": sum(1 for s in done_seeds if str_by[(s, a)]["status"] != "finish"),
                    "mean": round(m, 4),
                    "sd": round(sd, 4),
                    "min": min(pcs),
                    "le_175": sum(1 for x in pcs if x <= 175),
                }
            summary["strength_64"]["arms"] = arms_s
            contrasts = {}
            for a, b in (("adapt_48", "fixed_48"), ("adapt_96", "fixed_48"), ("adapt_96", "adapt_48")):
                vec = [str_by[(s, a)]["pieces"] - str_by[(s, b)]["pieces"] for s in done_seeds]
                m = sum(vec) / len(vec)
                sd = math.sqrt(sum((x - m) ** 2 for x in vec) / max(1, len(vec) - 1))
                lo, hi = boot_ci(vec)
                contrasts[f"{a} - {b}"] = {
                    "mean": round(m, 4),
                    "sd": round(sd, 4),
                    "se": round(sd / math.sqrt(len(vec)), 4),
                    "ci95": [round(lo, 4), round(hi, 4)],
                    "neg_wins": sum(1 for x in vec if x < 0),
                    "ties": sum(1 for x in vec if x == 0),
                    "pos_losses": sum(1 for x in vec if x > 0),
                }
            summary["strength_64"]["contrasts"] = contrasts

        (BASE_DIR / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
        print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
