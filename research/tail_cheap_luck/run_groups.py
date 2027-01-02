#!/usr/bin/env python3
"""Run next N unfinished SMC groups from seeds_20.txt and append immediately to results/tail_165_groups.csv."""
import os
import subprocess
import sys

SEEDS_FILE = "research/tail_cheap_luck/seeds_20.txt"
OUT_CSV = "research/tail_cheap_luck/results/tail_165_groups.csv"
BIN = "./target/release/examples/tail_cheap_luck"
FIT = "-8.92,1.8660,1.363,0.7540,0.5299"
TARGET = "165"
SPEC = "12:177:12"
THREADS = "4"
START = "allin"
ARMS = ["allin", "cheap_luck"]


def main():
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    all_seeds = [l.strip() for l in open(SEEDS_FILE) if l.strip()]
    done = {}
    if os.path.exists(OUT_CSV):
        for line in open(OUT_CSV):
            parts = line.strip().split(",")
            if len(parts) >= 13:
                done.setdefault(parts[0], set()).add(parts[1])
    todo = [
        s
        for s in all_seeds
        if not ("start" in done.get(s, set()) and all(a in done.get(s, set()) for a in ARMS))
    ]
    pick = todo[:count]
    if not pick:
        print(f"All {len(all_seeds)} groups already complete!")
        return
    already = len(all_seeds) - len(todo)
    print(f"Running {len(pick)} group(s) ({already}/{len(all_seeds)} already done)...", flush=True)
    env = os.environ.copy()
    env["GUIDE_LITE"] = "1"
    env["GUIDE_W"] = "16:8"
    for idx, s in enumerate(pick, 1):
        p = subprocess.Popen(
            [BIN, FIT, TARGET, SPEC, THREADS, START] + ARMS,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            bufsize=1,
            env=env,
        )
        p.stdin.write(s + "\n")
        p.stdin.close()
        rows = []
        for line in p.stdout:
            line = line.strip()
            if not line:
                continue
            rows.append(line)
            print(f"  {line}", flush=True)
        p.wait()
        assert p.returncode == 0, f"tail_cheap_luck exited with {p.returncode}"
        with open(OUT_CSV, "a") as f:
            for r in rows:
                f.write(r + "\n")
            f.flush()
        print(f"Completed {already + idx}/{len(all_seeds)} (seed {s})", flush=True)


if __name__ == "__main__":
    main()
