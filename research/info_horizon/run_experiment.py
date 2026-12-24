#!/usr/bin/env python3
"""Runner & statistical analyzer for the 2x2 Information-Horizon Phase Transition study (Neon)."""
import argparse
import concurrent.futures
import json
import math
import os
import random
import subprocess
from pathlib import Path

ARMS = ("legal", "hole9", "hole_inf", "piece", "both")
BASE_DIR = Path(__file__).resolve().parent


def draw_fresh_seeds(n: int, out_path: Path):
    used = set()
    # Collect any existing seed files in repo / known commits to guarantee zero overlap
    for p in Path("/home/antigravity/jush0147/DigKiwi/research").rglob("*seed*.txt"):
        for line in p.read_text().splitlines():
            s = line.strip()
            if s.isdigit():
                used.add(s)
    try:
        out = subprocess.check_output(
            ["git", "show", "58e545d0:research/dense_leaf/seeds.txt"], text=True
        )
        for line in out.splitlines():
            if line.strip().isdigit():
                used.add(line.strip())
    except Exception:
        pass
    seeds = []
    seen = set()
    while len(seeds) < n:
        s = str(int.from_bytes(os.urandom(8), "little"))
        if int(s) > 10_000_000 and s not in used and s not in seen:
            seeds.append(s)
            seen.add(s)
    out_path.write_text("\n".join(seeds) + "\n")
    print(f"Drew {len(seeds)} fresh OS-random seeds (excluded {len(used)} historical) -> {out_path}")


def run_one(binary: str, seed: str, arm: str, samples: int):
    cmd = [
        binary,
        "--seed", seed,
        "--arm", arm,
        "--samples", str(samples),
        "--threads", "1",
    ]
    out = subprocess.check_output(cmd, text=True).strip()
    return json.loads(out)


def run_shard(binary: str, seeds_path: Path, results_path: Path, start: int, end: int, samples: int, workers: int):
    seeds = [l.strip() for l in seeds_path.read_text().splitlines() if l.strip()]
    done = set()
    if results_path.exists():
        for line in results_path.read_text().splitlines():
            if line.strip():
                rec = json.loads(line)
                done.add((rec["seed"], rec["arm"]))
    jobs = []
    for seed in seeds[start:end]:
        for arm in ARMS:
            if (seed, arm) not in done:
                jobs.append((seed, arm))
    print(f"Shard [{start}:{end}]: {len(jobs)} jobs to run ({len(done)} already done)", flush=True)
    if not jobs:
        return
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex, results_path.open("a") as f:
        futs = {ex.submit(run_one, binary, s, a, samples): (s, a) for s, a in jobs}
        completed = 0
        for fut in concurrent.futures.as_completed(futs):
            rec = fut.result()
            f.write(json.dumps(rec) + "\n")
            f.flush()
            completed += 1
            if completed % 20 == 0 or completed == len(jobs):
                print(f"  progress: {completed}/{len(jobs)} (last: seed={rec['seed'][:8]}.. arm={rec['arm']} pcs={rec['pieces']} {rec['wall_ms']}ms)", flush=True)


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


def analyze(seeds_path: Path, results_path: Path, out_path: Path):
    seeds = [l.strip() for l in seeds_path.read_text().splitlines() if l.strip()]
    by_key = {}
    for line in results_path.read_text().splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        by_key[(rec["seed"], rec["arm"])] = rec

    n = len(seeds)
    for s in seeds:
        for a in ARMS:
            assert (s, a) in by_key, f"missing ({s}, {a})"

    summary = {"n_seeds": n, "arms": {}, "contrasts": {}, "phases": {}}
    for a in ARMS:
        recs = [by_key[(s, a)] for s in seeds]
        pcs = [r["pieces"] for r in recs]
        topouts = sum(1 for r in recs if r["status"] != "finish")
        m = sum(pcs) / n
        sd = math.sqrt(sum((p - m) ** 2 for p in pcs) / (n - 1))
        summary["arms"][a] = {
            "games": n,
            "topouts": topouts,
            "mean": round(m, 4),
            "sd": round(sd, 4),
            "min": min(pcs),
            "max": max(pcs),
            "le_175": sum(1 for p in pcs if p <= 175),
            "le_180": sum(1 for p in pcs if p <= 180),
            "mean_g": round(sum(r["mean_g"] for r in recs) / n, 3),
            "pct_g_le_4": round(sum(r["pct_g_le_4"] for r in recs) / n, 2),
            "mean_pcs_early": round(sum(r["pcs_early"] for r in recs) / n, 3),
            "mean_pcs_mid": round(sum(r["pcs_mid"] for r in recs) / n, 3),
            "mean_pcs_end": round(sum(r["pcs_end"] for r in recs) / n, 3),
            "mean_wall_ms": round(sum(r["wall_ms"] for r in recs) / n, 1),
        }

    def diff_vec(a, b, field="pieces"):
        return [by_key[(s, a)][field] - by_key[(s, b)][field] for s in seeds]

    d_93 = diff_vec("hole9", "legal")
    d_h9plus = diff_vec("hole_inf", "hole9")
    d_h = diff_vec("hole_inf", "legal")
    d_p = diff_vec("piece", "legal")
    d_both = diff_vec("both", "legal")
    inter = [db - (dh + dp) for db, dh, dp in zip(d_both, d_h, d_p)]
    # Also 9/3-specific piece vs hole ratio
    contrasts = {
        "delta_93 (hole9 - legal)": d_93,
        "delta_h9plus (hole_inf - hole9)": d_h9plus,
        "delta_H (hole_inf - legal)": d_h,
        "delta_P (piece - legal)": d_p,
        "delta_Both (both - legal)": d_both,
        "interaction (Both - H - P)": inter,
        "both_minus_piece (both - piece)": diff_vec("both", "piece"),
        "both_minus_hole_inf (both - hole_inf)": diff_vec("both", "hole_inf"),
    }
    for name, vec in contrasts.items():
        st = stat_vec(vec)
        st["neg_wins"] = sum(1 for x in vec if x < 0)
        st["ties"] = sum(1 for x in vec if x == 0)
        st["pos_losses"] = sum(1 for x in vec if x > 0)
        summary["contrasts"][name] = st

    for ph in ("pcs_early", "pcs_mid", "pcs_end"):
        summary["phases"][ph] = {
            "delta_93": stat_vec(diff_vec("hole9", "legal", ph)),
            "delta_H": stat_vec(diff_vec("hole_inf", "legal", ph)),
            "delta_P": stat_vec(diff_vec("piece", "legal", ph)),
            "delta_Both": stat_vec(diff_vec("both", "legal", ph)),
        }

    out_path.write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--draw-seeds", type=int, default=0)
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--analyze", action="store_true")
    ap.add_argument("--bin", default="target/release/digkiwi-info-horizon")
    ap.add_argument("--seeds", default=str(BASE_DIR / "blind_seeds_128.txt"))
    ap.add_argument("--results", default=str(BASE_DIR / "results.jsonl"))
    ap.add_argument("--summary", default=str(BASE_DIR / "summary.json"))
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--end", type=int, default=128)
    ap.add_argument("--samples", type=int, default=1)
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()

    if args.draw_seeds > 0:
        draw_fresh_seeds(args.draw_seeds, Path(args.seeds))
    if args.run:
        run_shard(args.bin, Path(args.seeds), Path(args.results), args.start, args.end, args.samples, args.workers)
    if args.analyze:
        analyze(Path(args.seeds), Path(args.results), Path(args.summary))


if __name__ == "__main__":
    main()
