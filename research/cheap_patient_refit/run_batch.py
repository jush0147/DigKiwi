#!/usr/bin/env python3
"""Run next N unfinished blind seeds from seeds_128.txt across 4 parallel THREADS=1 workers
and stream-append each completed pair immediately to results/games_128_paired.csv."""
import os
import subprocess
import sys
import threading

SEEDS_FILE = "research/cheap_patient_refit/seeds_128.txt"
OUT_CSV = "research/cheap_patient_refit/results/games_128_paired.csv"
BIN = "./target/release/examples/cheap_patient_audit"
ARMS = ["steady_36", "cheap_refit_36"]


def main():
    batch_size = int(sys.argv[1]) if len(sys.argv) > 1 else 12
    all_seeds = [l.strip() for l in open(SEEDS_FILE) if l.strip()]
    done = {}
    if os.path.exists(OUT_CSV):
        for line in open(OUT_CSV):
            parts = line.strip().split(",")
            if len(parts) == 8 and parts[0] != "arm":
                done.setdefault(parts[1], set()).add(parts[0])
    todo = [s for s in all_seeds if not all(a in done.get(s, set()) for a in ARMS)]
    pick = todo[:batch_size]
    if not pick:
        print(f"All {len(all_seeds)} pairs already complete!")
        return
    already = len(all_seeds) - len(todo)
    print(f"Running {len(pick)} pairs ({already}/{len(all_seeds)} already done)...", flush=True)
    chunks = [pick[i::4] for i in range(4)]
    env = os.environ.copy()
    env["THREADS"] = "1"
    lock = threading.Lock()
    buf = {}
    added = [0]

    def worker(chunk):
        if not chunk:
            return
        p = subprocess.Popen(
            [BIN] + ARMS,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            bufsize=1,
            env=env,
        )
        p.stdin.write("\n".join(chunk) + "\n")
        p.stdin.close()
        for line in p.stdout:
            line = line.strip()
            parts = line.split(",")
            if len(parts) != 8:
                continue
            arm, seed = parts[0], parts[1]
            with lock:
                buf.setdefault(seed, {})[arm] = line
                if all(a in buf[seed] for a in ARMS):
                    with open(OUT_CSV, "a") as f:
                        for a in ARMS:
                            f.write(buf[seed][a] + "\n")
                        f.flush()
                    del buf[seed]
                    added[0] += 1
                    print(f"  done {already + added[0]}/{len(all_seeds)} (seed {seed})", flush=True)
        p.wait()
        assert p.returncode == 0, f"worker exited with {p.returncode}"

    threads = [threading.Thread(target=worker, args=(c,)) for c in chunks]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    print(f"Added {added[0]} pairs -> {already + added[0]}/{len(all_seeds)} complete!", flush=True)


if __name__ == "__main__":
    main()
