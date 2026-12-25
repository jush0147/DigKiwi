#!/usr/bin/env python3
"""Dev screener & frozen blind runner for legacy voting/horizon audit (PRIOR, MARGIN, horizon)."""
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
    "base": [],
    "prior_0": ["--prior", "0"],
    "prior_5": ["--prior", "5"],
    "margin_500": ["--margin", "500"],
    "margin_2000": ["--margin", "2000"],
    "margin_3500": ["--margin", "3500"],
    "horizon_12": ["--horizon", "12"],
}


def run_one(binary: str, seed: str, arm: str, samples: int = 1):
    cmd = [
        binary,
        "--strategy", "wide_v2",
        "--samples", str(samples),
        "--threads", "1",
        "--leaf",
        "--seed", seed,
    ] + ARMS[arm]
    t0 = time.perf_counter()
    out = subprocess.check_output(cmd, text=True).strip()
    wall_s = time.perf_counter() - t0
    summ = json.loads(out)
    return {
        "seed": seed,
        "arm": arm,
        "samples": samples,
        "status": summ["status"],
        "pieces": summ["pieces"],
        "wall_s": round(wall_s, 3),
    }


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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bin", default="target/release/digkiwi-play")
    ap.add_argument("--seeds-file", default=None)
    ap.add_argument("--dev-n", type=int, default=24)
    ap.add_argument("--arms", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--samples", type=int, default=1)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--end", type=int, default=999999)
    ap.add_argument("--analyze", action="store_true")
    args = ap.parse_args()

    if args.seeds_file:
        seeds = [l.strip() for l in Path(args.seeds_file).read_text().splitlines() if l.strip()]
    else:
        seeds = [str(1001 + i) for i in range(args.dev_n)]

    out_path = Path(args.out)
    done = set()
    if out_path.exists():
        for line in out_path.read_text().splitlines():
            if line.strip():
                r = json.loads(line)
                done.add((r["seed"], r["arm"]))

    slice_seeds = seeds[args.start:min(args.end, len(seeds))]
    jobs = [(s, a) for a in args.arms for s in slice_seeds if (s, a) not in done]
    print(f"Running {len(jobs)} jobs ({len(done)} already done) -> {out_path}", flush=True)
    if jobs:
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as ex, out_path.open("a") as f:
            futs = {ex.submit(run_one, args.bin, s, a, args.samples): (s, a) for s, a in jobs}
            k = 0
            for fut in concurrent.futures.as_completed(futs):
                rec = fut.result()
                f.write(json.dumps(rec) + "\n")
                f.flush()
                k += 1
                if k % 12 == 0 or k == len(jobs):
                    print(f"  progress: {k}/{len(jobs)} (last: {rec['arm']}={rec['pieces']}p {rec['wall_s']:.1f}s)", flush=True)

    if args.analyze:
        by = {}
        for line in out_path.read_text().splitlines():
            if line.strip():
                r = json.loads(line)
                by[(r["seed"], r["arm"])] = r
        present = [a for a in ARMS if all((s, a) in by for s in seeds)]
        summary = {"n_seeds": len(seeds), "arms": {}, "vs_base": {}}
        for a in present:
            pcs = [by[(s, a)]["pieces"] for s in seeds]
            m = sum(pcs) / len(pcs)
            sd = math.sqrt(sum((x - m) ** 2 for x in pcs) / max(1, len(pcs) - 1))
            mw = sum(by[(s, a)]["wall_s"] for s in seeds) / len(seeds)
            summary["arms"][a] = {
                "mean": round(m, 4),
                "sd": round(sd, 4),
                "min": min(pcs),
                "le_175": sum(1 for x in pcs if x <= 175),
                "mean_wall_s_1t": round(mw, 2),
            }
        if "base" in present:
            for a in present:
                if a == "base":
                    continue
                diffs = [by[(s, a)]["pieces"] - by[(s, "base")]["pieces"] for s in seeds]
                m = sum(diffs) / len(diffs)
                sd = math.sqrt(sum((x - m) ** 2 for x in diffs) / max(1, len(diffs) - 1))
                lo, hi = boot_ci(diffs)
                summary["vs_base"][a] = {
                    "mean": round(m, 4),
                    "se": round(sd / math.sqrt(len(diffs)), 4),
                    "ci95": [round(lo, 4), round(hi, 4)],
                    "neg_wins": sum(1 for x in diffs if x < 0),
                    "ties": sum(1 for x in diffs if x == 0),
                    "pos_losses": sum(1 for x in diffs if x > 0),
                }
        print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
