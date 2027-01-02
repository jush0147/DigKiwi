#!/usr/bin/env python3
"""
Resume-safe sequential runner for frozen blind Guided SMC groups (SOFT + Steady vs #430 all-in).
Runs specified group indices [start, end) one group at a time, streaming directly to per-group CSVs
under research/soft_steady_4pps/results/group_XX.csv.
"""
import os, subprocess, sys, time

ROOT = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(ROOT, "..", ".."))
BIN = os.path.join(REPO, "target", "release", "examples", "tail_cheap_luck")
SEEDS_FILE = os.path.join(ROOT, "blind_seeds_20.txt")
OUT_DIR = os.path.join(ROOT, "results")

FIT = "-8.92,1.8660,1.363,0.7540,0.5299"
TARGET = "165"
SPEC = "12:177:12"
THREADS = "4"
START_ARM = "allin"
ARMS = ["allin", "soft_spread_96", "soft_only_96"]


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(SEEDS_FILE) as f:
        seeds = [int(line.strip()) for line in f if line.strip() and not line.startswith("#")]
    if len(sys.argv) == 3:
        lo, hi = int(sys.argv[1]), int(sys.argv[2])
    elif len(sys.argv) == 2:
        lo, hi = int(sys.argv[1]), int(sys.argv[1]) + 1
    else:
        lo, hi = 0, len(seeds)

    env = os.environ.copy()
    env["GUIDE_LITE"] = "1"
    env["GUIDE_W"] = "16:8"

    for idx in range(lo, hi):
        seed = seeds[idx]
        out_path = os.path.join(OUT_DIR, f"group_{idx:02d}.csv")
        if os.path.exists(out_path):
            with open(out_path) as f:
                lines = [l for l in f if l.strip() and not l.startswith("#")]
            if len(lines) >= 1 + len(ARMS):
                print(f"[SKIP] group_{idx:02d} (seed={seed}) already complete ({len(lines)} rows)", flush=True)
                continue
        t0 = time.time()
        print(f"[RUN ] group_{idx:02d} seed={seed} -> {out_path}", flush=True)
        cmd = [BIN, FIT, TARGET, SPEC, THREADS, START_ARM] + ARMS
        tmp_path = out_path + ".tmp"
        with open(tmp_path, "w") as out_f:
            proc = subprocess.run(
                cmd,
                input=f"{seed}\n",
                text=True,
                stdout=out_f,
                stderr=subprocess.PIPE,
                env=env,
                cwd=REPO,
            )
        if proc.returncode != 0:
            print(f"[ERR ] group_{idx:02d} failed rc={proc.returncode}: {proc.stderr}", flush=True)
            sys.exit(proc.returncode)
        os.replace(tmp_path, out_path)
        dt = time.time() - t0
        with open(out_path) as f:
            content = f.read().strip()
        print(f"[DONE] group_{idx:02d} in {dt:.1f}s:\n{content}\n", flush=True)


if __name__ == "__main__":
    main()
