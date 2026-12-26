#!/usr/bin/env python3
"""Paired 100L blind benchmark runner & analyzer for KITE_REPLAN v2 on wide_v2_48_net."""
import argparse
import json
import math
import os
import random
import subprocess
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
BIN = "/home/antigravity/jush0147/DigKiwi/target/release/digkiwi-play"

ARM_ENVS = {
    "base_w48": {},
    "replan_v2_w48": {
        "KITE_REPLAN": "3",
        "KITE_REPLAN_MODE": "regret",
        "KITE_REPLAN_ALPHA": "0.50",
        "KITE_REPLAN_MARGIN": "100",
        "KITE_REPLAN_W": "192",
        "KITE_REPLAN_WORLDS": "6",
        "KITE_REPLAN_WIDTH": "192",
        "KITE_REPLAN_FINAL": "64",
    },
}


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
    print(f"Drew {len(seeds)} fresh OS-random blind seeds -> {out_path}")


def run_one(arm: str, seed: str, threads: int = 4):
    env = os.environ.copy()
    for k in list(env.keys()):
        if k.startswith("KITE_REPLAN") or k == "KITE_SWAP_AUDIT":
            del env[k]
    env.update(ARM_ENVS[arm])
    t0 = time.perf_counter()
    out = subprocess.check_output(
        [
            BIN,
            "--strategy", "wide_v2",
            "--samples", "4",
            "--threads", str(threads),
            "--leaf",
            "--trace",
            "--seed", seed,
        ],
        text=True,
        env=env,
    )
    wall_s = time.perf_counter() - t0
    lines = [l for l in out.splitlines() if l.strip()]
    summ = json.loads(lines[-1])
    lats = [json.loads(l)["wall_us"] for l in lines[:-1]]
    gt250 = sum(1 for x in lats if x > 250_000)
    return {
        "arm": arm,
        "seed": seed,
        "pieces": summ["pieces"],
        "status": summ["status"],
        "wall_s": round(wall_s, 3),
        "locks": len(lats),
        "mean_ms": round(sum(lats) / max(1, len(lats)) / 1000.0, 2),
        "p95_ms": round(sorted(lats)[int(0.95 * len(lats))] / 1000.0, 2) if lats else 0.0,
        "gt250": gt250,
    }


def boot_ci(vals, n_boot=10000, seed=20261226):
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


def analyze(res_dir: Path):
    def load(arm):
        p = res_dir / f"{arm}.jsonl"
        if not p.exists():
            return {}
        return {json.loads(l)["seed"]: json.loads(l) for l in p.read_text().splitlines() if l.strip()}

    b = load("base_w48")
    t = load("replan_v2_w48")
    common = [s for s in b if s in t]
    bp = [b[s]["pieces"] for s in common]
    tp = [t[s]["pieces"] for s in common]
    diffs = [t[s]["pieces"] - b[s]["pieces"] for s in common]
    n = len(common)
    bm, tm, dm = sum(bp) / n, sum(tp) / n, sum(diffs) / n
    se = math.sqrt(sum((x - dm) ** 2 for x in diffs) / max(1, n - 1)) / math.sqrt(n)
    lo, hi = boot_ci(diffs)
    wins = sum(1 for x in diffs if x < 0)
    ties = sum(1 for x in diffs if x == 0)
    losses = sum(1 for x in diffs if x > 0)
    b_ms = sum(b[s]["mean_ms"] * b[s]["locks"] for s in common) / sum(b[s]["locks"] for s in common)
    t_ms = sum(t[s]["mean_ms"] * t[s]["locks"] for s in common) / sum(t[s]["locks"] for s in common)
    b_gt = 100.0 * sum(b[s]["gt250"] for s in common) / sum(b[s]["locks"] for s in common)
    t_gt = 100.0 * sum(t[s]["gt250"] for s in common) / sum(t[s]["locks"] for s in common)
    print(f"=== replan_v2_w48 vs base_w48 (N={n} paired 100L games) ===")
    print(f"  base_w48      : mean={bm:.2f}  mean_ms={b_ms:.1f}  >250ms={b_gt:.2f}%")
    print(f"  replan_v2_w48 : mean={tm:.2f}  mean_ms={t_ms:.1f}  >250ms={t_gt:.2f}%")
    print(f"  Paired diff   : {dm:+.3f} ± {se:.3f}  boot 95% CI [{lo:+.3f}, {hi:+.3f}]  W/T/L={wins}/{ties}/{losses}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--draw-seeds", type=int, default=0)
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--end", type=int, default=48)
    ap.add_argument("--analyze", action="store_true")
    args = ap.parse_args()

    seeds_path = BASE_DIR / "blind_seeds_48.txt"
    res_dir = BASE_DIR / "results"
    res_dir.mkdir(parents=True, exist_ok=True)
    if args.draw_seeds > 0:
        draw_seeds(args.draw_seeds, seeds_path)
        return
    if args.analyze:
        analyze(res_dir)
        return
    seeds = [l.strip() for l in seeds_path.read_text().splitlines() if l.strip()]
    fb = res_dir / "base_w48.jsonl"
    ft = res_dir / "replan_v2_w48.jsonl"
    for idx in range(args.start, min(args.end, len(seeds))):
        sd = seeds[idx]
        rb = run_one("base_w48", sd)
        with fb.open("a") as f:
            f.write(json.dumps(rb) + "\n")
        rt = run_one("replan_v2_w48", sd)
        with ft.open("a") as f:
            f.write(json.dumps(rt) + "\n")
        print(
            f"[{idx+1:2d}/{args.end}] seed={sd} base={rb['pieces']}({rb['mean_ms']}ms) "
            f"v2={rt['pieces']}({rt['mean_ms']}ms) diff={rt['pieces']-rb['pieces']:+d}",
            flush=True,
        )


if __name__ == "__main__":
    main()
