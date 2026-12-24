#!/usr/bin/env python3
"""Targeted 128-seed ablation resolving #115 (-5.89) vs #120 (-10.73):
Compares existing #115 legal/both against both_p0 (zero shared-prefix prior),
both_s6 (+6 imagined suffix pieces after H=10..12), and both_s6_p0 (both)."""
import argparse
import concurrent.futures
import json
import math
import random
import subprocess
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
NEW_ARMS = ("both_p0", "both_s6", "both_s6_p0")


def run_one(binary: str, seed: str, arm: str):
    out = subprocess.check_output(
        [binary, "--seed", seed, "--arm", arm, "--samples", "1", "--threads", "1"],
        text=True,
    ).strip()
    return json.loads(out)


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


def stat_vec(vals):
    n = len(vals)
    m = sum(vals) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in vals) / max(1, n - 1))
    lo, hi = boot_ci(vals)
    return {
        "mean": round(m, 4),
        "sd": round(sd, 4),
        "se": round(sd / math.sqrt(n), 4),
        "ci95": [round(lo, 4), round(hi, 4)],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bin", default="target/release/digkiwi-info-horizon")
    ap.add_argument("--arms", nargs="+", default=list(NEW_ARMS))
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--analyze-only", action="store_true")
    args = ap.parse_args()

    seeds = [l.strip() for l in (BASE_DIR / "blind_seeds_128.txt").read_text().splitlines() if l.strip()]
    out_jsonl = BASE_DIR / "suffix_ablation.jsonl"

    done = set()
    if out_jsonl.exists():
        for line in out_jsonl.read_text().splitlines():
            if line.strip():
                r = json.loads(line)
                done.add((r["seed"], r["arm"]))

    if not args.analyze_only:
        jobs = [(s, a) for a in args.arms for s in seeds if (s, a) not in done]
        print(f"Running {len(jobs)} jobs ({len(done)} already done)...", flush=True)
        if jobs:
            with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as ex, out_jsonl.open("a") as f:
                futs = {ex.submit(run_one, args.bin, s, a): (s, a) for s, a in jobs}
                k = 0
                for fut in concurrent.futures.as_completed(futs):
                    rec = fut.result()
                    f.write(json.dumps(rec) + "\n")
                    f.flush()
                    k += 1
                    if k % 32 == 0 or k == len(jobs):
                        print(f"  progress: {k}/{len(jobs)} (last: arm={rec['arm']} pcs={rec['pieces']} {rec['wall_ms']}ms)", flush=True)

    # Load baseline results.jsonl + suffix_ablation.jsonl
    by_key = {}
    for p in (BASE_DIR / "results.jsonl", out_jsonl):
        if p.exists():
            for line in p.read_text().splitlines():
                if line.strip():
                    r = json.loads(line)
                    by_key[(r["seed"], r["arm"])] = r

    present_arms = [a for a in ("legal", "both", "both_p0", "both_s6", "both_s6_p0") if all((s, a) in by_key for s in seeds)]
    summary = {"n_seeds": len(seeds), "arms": {}, "contrasts": {}}
    for a in present_arms:
        recs = [by_key[(s, a)] for s in seeds]
        pcs = [r["pieces"] for r in recs]
        m = sum(pcs) / len(pcs)
        sd = math.sqrt(sum((p - m) ** 2 for p in pcs) / (len(pcs) - 1))
        summary["arms"][a] = {
            "games": len(pcs),
            "topouts": sum(1 for r in recs if r["status"] != "finish"),
            "mean": round(m, 4),
            "sd": round(sd, 4),
            "min": min(pcs),
            "le_170": sum(1 for p in pcs if p <= 170),
            "le_175": sum(1 for p in pcs if p <= 175),
            "mean_wall_ms": round(sum(r["wall_ms"] for r in recs) / len(pcs), 1),
        }

    pairs = [
        ("both - legal", "both", "legal"),
        ("both_p0 - legal", "both_p0", "legal"),
        ("both_s6 - legal", "both_s6", "legal"),
        ("both_s6_p0 - legal", "both_s6_p0", "legal"),
        ("both_p0 - both (zero-prior effect)", "both_p0", "both"),
        ("both_s6 - both (+6 suffix effect)", "both_s6", "both"),
        ("both_s6_p0 - both (suffix + zero-prior)", "both_s6_p0", "both"),
        ("both_s6_p0 - both_s6 (zero-prior given +6 suffix)", "both_s6_p0", "both_s6"),
    ]
    for label, a, b in pairs:
        if a in present_arms and b in present_arms:
            vec = [by_key[(s, a)]["pieces"] - by_key[(s, b)]["pieces"] for s in seeds]
            st = stat_vec(vec)
            st["neg_wins"] = sum(1 for x in vec if x < 0)
            st["ties"] = sum(1 for x in vec if x == 0)
            st["pos_losses"] = sum(1 for x in vec if x > 0)
            summary["contrasts"][label] = st

    out_json = BASE_DIR / "suffix_ablation_summary.json"
    out_json.write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
