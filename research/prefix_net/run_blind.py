#!/usr/bin/env python3
"""Frozen blind benchmark runner & analyzer for shared-prefix dense-net reranking (Neon)."""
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


def run_one(binary: str, seed: str, arm: str, samples: int, threads: int, trace: bool):
    cmd = [
        binary,
        "--strategy", "wide_v2",
        "--samples", str(samples),
        "--threads", str(threads),
        "--leaf",
        "--seed", seed,
    ]
    if arm == "prefix_net":
        cmd.append("--prefix-net")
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
        "samples": samples,
        "threads": threads,
        "status": summ["status"],
        "pieces": summ["pieces"],
        "wall_s": round(wall_s, 3),
    }
    if trace:
        rec["lats"] = [json.loads(l)["wall_us"] for l in lines[:-1]]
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
    ap.add_argument("--run-strength", action="store_true")
    ap.add_argument("--run-latency", action="store_true")
    ap.add_argument("--analyze", action="store_true")
    ap.add_argument("--bin", default="target/release/digkiwi-play")
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--end", type=int, default=128)
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()

    seeds_path = BASE_DIR / "blind_seeds_128.txt"
    str_path = BASE_DIR / "strength_128.jsonl"
    lat_path = BASE_DIR / "latency_s4_8.jsonl"

    if args.draw_seeds > 0:
        draw_seeds(args.draw_seeds, seeds_path)

    if args.run_strength:
        seeds = [l.strip() for l in seeds_path.read_text().splitlines() if l.strip()]
        done = set()
        if str_path.exists():
            for line in str_path.read_text().splitlines():
                if line.strip():
                    r = json.loads(line)
                    done.add((r["seed"], r["arm"]))
        jobs = [(seeds[i], a) for i in range(args.start, args.end) for a in ("base", "prefix_net") if (seeds[i], a) not in done]
        print(f"Strength shard [{args.start}:{args.end}]: {len(jobs)} jobs ({len(done)} already done)", flush=True)
        if jobs:
            with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as ex, str_path.open("a") as f:
                futs = {ex.submit(run_one, args.bin, s, a, 1, 1, False): (s, a) for s, a in jobs}
                k = 0
                for fut in concurrent.futures.as_completed(futs):
                    rec = fut.result()
                    f.write(json.dumps(rec) + "\n")
                    f.flush()
                    k += 1
                    if k % 16 == 0 or k == len(jobs):
                        print(f"  progress: {k}/{len(jobs)} (last: {rec['arm']}={rec['pieces']}p {rec['wall_s']:.1f}s)", flush=True)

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
                order = ("base", "prefix_net") if idx % 2 == 0 else ("prefix_net", "base")
                msg = []
                for arm in order:
                    if (seed, arm) in done:
                        continue
                    rec = run_one(args.bin, seed, arm, samples=4, threads=4, trace=True)
                    f.write(json.dumps(rec) + "\n")
                    f.flush()
                    msg.append(f"{arm}={rec['pieces']}p/{rec['wall_s']:.2f}s")
                if msg:
                    print(f"[LAT-S4 {idx+1}/{args.end}] seed={seed[:10]}.. " + " | ".join(msg), flush=True)

    if args.analyze:
        seeds = [l.strip() for l in seeds_path.read_text().splitlines() if l.strip()]
        summary = {"strength_s1_128": {}, "latency_s4_8": {}}

        if str_path.exists():
            by = {}
            for line in str_path.read_text().splitlines():
                if line.strip():
                    r = json.loads(line)
                    by[(r["seed"], r["arm"])] = r
            done_s = [s for s in seeds if (s, "base") in by and (s, "prefix_net") in by]
            summary["strength_s1_128"]["n_seeds"] = len(done_s)
            if done_s:
                for a in ("base", "prefix_net"):
                    pcs = [by[(s, a)]["pieces"] for s in done_s]
                    m = sum(pcs) / len(pcs)
                    sd = math.sqrt(sum((x - m) ** 2 for x in pcs) / max(1, len(pcs) - 1))
                    summary["strength_s1_128"][a] = {
                        "games": len(pcs),
                        "topouts": sum(1 for s in done_s if by[(s, a)]["status"] != "finish"),
                        "mean": round(m, 4),
                        "sd": round(sd, 4),
                        "min": min(pcs),
                        "le_175": sum(1 for x in pcs if x <= 175),
                    }
                diffs = [by[(s, "prefix_net")]["pieces"] - by[(s, "base")]["pieces"] for s in done_s]
                m = sum(diffs) / len(diffs)
                sd = math.sqrt(sum((x - m) ** 2 for x in diffs) / max(1, len(diffs) - 1))
                lo, hi = boot_ci(diffs)
                summary["strength_s1_128"]["prefix_net_minus_base"] = {
                    "mean": round(m, 4),
                    "sd": round(sd, 4),
                    "se": round(sd / math.sqrt(len(diffs)), 4),
                    "ci95": [round(lo, 4), round(hi, 4)],
                    "neg_wins": sum(1 for x in diffs if x < 0),
                    "ties": sum(1 for x in diffs if x == 0),
                    "pos_losses": sum(1 for x in diffs if x > 0),
                }

        if lat_path.exists():
            by = {}
            for line in lat_path.read_text().splitlines():
                if line.strip():
                    r = json.loads(line)
                    by[(r["seed"], r["arm"])] = r
            s8 = [s for s in seeds[:8] if (s, "base") in by and (s, "prefix_net") in by]
            if s8:
                for a in ("base", "prefix_net"):
                    all_l = [x for s in s8 for x in by[(s, a)]["lats"]]
                    summary["latency_s4_8"][a] = summarize_lat(all_l)
                pcts, mss = [], []
                for s in s8:
                    bm = sum(by[(s, "base")]["lats"]) / len(by[(s, "base")]["lats"]) / 1000.0
                    pm = sum(by[(s, "prefix_net")]["lats"]) / len(by[(s, "prefix_net")]["lats"]) / 1000.0
                    pcts.append(100.0 * (pm - bm) / bm)
                    mss.append(pm - bm)
                summary["latency_s4_8"]["overhead_ms"] = round(sum(mss) / len(mss), 2)
                summary["latency_s4_8"]["overhead_pct"] = round(sum(pcts) / len(pcts), 2)

        (BASE_DIR / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
        print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
