#!/usr/bin/env python3
"""Paired 64-game 100L blind benchmark runner & bootstrap analyzer for blend0_40 vs base_w48."""
import argparse
import json
import math
import os
import random
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BIN = ROOT / "target/release/digkiwi-play"
SEEDS_FILE = Path(__file__).resolve().parent / "blind_seeds_64.txt"
RES_DIR = Path(__file__).resolve().parent / "results"

ARMS = {
    "base_w48": {},
    "blend0_40": {
        "KITE_NC_MODE": "blend0",
        "KITE_NC_P": "256",
        "KITE_NC_ALPHA_PCT": "40",
    },
}


def run_one(arm_name: str, seed: str) -> dict:
    env = os.environ.copy()
    env.pop("KITE_NC_MODE", None)
    env.pop("KITE_NC_P", None)
    env.pop("KITE_NC_K", None)
    env.pop("KITE_NC_ALPHA_PCT", None)
    env.update(ARMS[arm_name])
    cmd = [
        str(BIN),
        "--strategy", "wide_v2",
        "--samples", "4",
        "--threads", "4",
        "--leaf",
        "--trace",
        "--seed", seed,
    ]
    t0 = time.perf_counter()
    proc = subprocess.run(cmd, env=env, capture_output=True, text=True, check=True)
    wall_s = time.perf_counter() - t0
    lines = [l for l in proc.stdout.splitlines() if l.strip()]
    summary = json.loads(lines[-1])
    us_list = [json.loads(l)["wall_us"] for l in lines[:-1]]
    us_sorted = sorted(us_list)
    n_locks = len(us_list)
    mean_ms = (sum(us_list) / n_locks / 1000.0) if n_locks else 0.0
    p95_ms = (us_sorted[int(0.95 * (n_locks - 1))] / 1000.0) if n_locks else 0.0
    gt250 = sum(1 for u in us_list if u > 250_000)
    return {
        "arm": arm_name,
        "seed": seed,
        "pieces": summary["pieces"],
        "status": summary["status"],
        "wall_s": round(wall_s, 3),
        "locks": n_locks,
        "mean_ms": round(mean_ms, 2),
        "p95_ms": round(p95_ms, 2),
        "gt250": gt250,
    }


def analyze():
    base = [json.loads(l) for l in (RES_DIR / "base_w48.jsonl").open() if l.strip()]
    trt = [json.loads(l) for l in (RES_DIR / "blend0_40.jsonl").open() if l.strip()]
    assert len(base) == len(trt), (len(base), len(trt))
    assert [r["seed"] for r in base] == [r["seed"] for r in trt]
    n = len(base)
    diffs = [b["pieces"] - a["pieces"] for a, b in zip(base, trt)]
    mean_d = sum(diffs) / n
    sd_d = math.sqrt(sum((d - mean_d) ** 2 for d in diffs) / (n - 1))
    se_d = sd_d / math.sqrt(n)
    rng = random.Random(20261227)
    boots = sorted(sum(diffs[rng.randrange(n)] for _ in range(n)) / n for _ in range(10000))
    lo, hi = boots[250], boots[9750]
    w = sum(1 for d in diffs if d < 0)
    t = sum(1 for d in diffs if d == 0)
    l = sum(1 for d in diffs if d > 0)

    print(f"=== blend0_40 vs base_w48 (N={n} paired 100L games) ===")
    for name, rows in [("base_w48", base), ("blend0_40", trt)]:
        pcs = [r["pieces"] for r in rows]
        m_pcs = sum(pcs) / n
        sd_pcs = math.sqrt(sum((x - m_pcs) ** 2 for x in pcs) / (n - 1))
        tot_locks = sum(r["locks"] for r in rows)
        tot_gt250 = sum(r["gt250"] for r in rows)
        m_ms = sum(r["mean_ms"] * r["locks"] for r in rows) / tot_locks
        m_p95 = sum(r["p95_ms"] for r in rows) / n
        fin = sum(1 for r in rows if r["status"] == "finish")
        print(
            f"  {name:10s}: fin={fin}/{n} mean={m_pcs:.2f} (±{sd_pcs:.2f}) "
            f"mean_ms={m_ms:.1f} mean_p95={m_p95:.1f} >250ms={100*tot_gt250/tot_locks:.2f}% ({tot_gt250}/{tot_locks})"
        )
    print(f"  Paired diff : {mean_d:+.3f} ± {se_d:.3f}  boot 95% CI [{lo:+.3f}, {hi:+.3f}]  W/T/L={w}/{t}/{l}  sum={sum(diffs):+d}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--end", type=int, default=64)
    ap.add_argument("--analyze", action="store_true")
    args = ap.parse_args()
    if args.analyze:
        analyze()
        return

    RES_DIR.mkdir(parents=True, exist_ok=True)
    seeds = [l.strip() for l in SEEDS_FILE.open() if l.strip()]
    f_base = (RES_DIR / "base_w48.jsonl").open("a")
    f_trt = (RES_DIR / "blend0_40.jsonl").open("a")
    for idx in range(args.start, min(args.end, len(seeds))):
        s = seeds[idx]
        ra = run_one("base_w48", s)
        rb = run_one("blend0_40", s)
        f_base.write(json.dumps(ra) + "\n"); f_base.flush()
        f_trt.write(json.dumps(rb) + "\n"); f_trt.flush()
        diff = rb["pieces"] - ra["pieces"]
        print(
            f"[{idx+1:2d}/{args.end}] seed={s} base={ra['pieces']}({ra['mean_ms']}ms) "
            f"blend0_40={rb['pieces']}({rb['mean_ms']}ms) diff={diff:+d}",
            flush=True,
        )


if __name__ == "__main__":
    main()
