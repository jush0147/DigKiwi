#!/usr/bin/env python3
"""Run an interleaved, bounded experiment and append one audited game at a time."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import json
from pathlib import Path
import random
import subprocess
import sys
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
BINARY = ROOT / "target/release/examples/full_cheese"


def key(game):
    return (*[game[field] for field in ("task", "seed", "debt", "profile", "reveal", "gate")],
            game.get("variant", "base"))


def run(case, seconds, cpu_seconds=None):
    command = [BINARY, *map(str, case)]
    if cpu_seconds is not None:
        command = ["prlimit", f"--cpu={cpu_seconds}:{cpu_seconds + 5}", "--", *command]
    try:
        child = subprocess.run(
            command, cwd=ROOT, capture_output=True,
            text=True, check=True, timeout=seconds,
        )
    except subprocess.CalledProcessError as error:
        raise RuntimeError(f"{case}: {error.stderr.strip()}") from error
    game = json.loads(child.stdout)
    if key(game) != case:
        raise ValueError(f"Expected {case}, received {key(game)}")
    return game


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("phase")
    cli.add_argument("output", type=Path)
    cli.add_argument("--workers", type=int, default=4, choices=range(1, 5))
    cli.add_argument("--plan", type=Path, default=HERE / "plan.json")
    args = cli.parse_args()
    phases = json.loads(args.plan.read_text())["phases"]
    phase = phases[args.phase]
    arms = phase.get("arms")
    if arms is None:
        arms = [(debt, gate, "base") for debt, gate in product(phase["debts"], phase["gates"])]
    cases = [
        (task, seed, debt, profile, reveal, gate, variant)
        for task, seed_start in phase["seed_starts"].items()
        for seed in range(seed_start, seed_start + phase["n_per_task"])
        for (debt, gate, variant), profile, reveal in product(arms, phase["profiles"], phase["reveals"])
    ]
    random.Random(phase["order_seed"]).shuffle(cases)
    done = set()
    if args.output.exists():
        with args.output.open() as raw:
            for line in raw:
                game_key = key(json.loads(line))
                if game_key in done or game_key not in cases:
                    raise ValueError(f"Unexpected or duplicate result {game_key}")
                done.add(game_key)

    deadline = time.monotonic() + phase["wall_seconds"]

    def within_budget(case):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return None
        return run(case, min(remaining, phase["game_seconds"]), phase.get("cpu_seconds"))

    todo = [case for case in cases if case not in done]
    with args.output.open("a") as raw, ThreadPoolExecutor(max_workers=args.workers) as pool:
        # Take batches so an audit failure stops new games and leaves completed data intact.
        for offset in range(0, len(todo), args.workers):
            failures = []
            futures = [pool.submit(within_budget, case) for case in todo[offset:offset + args.workers]]
            for future in futures:
                try:
                    game = future.result()
                except (RuntimeError, subprocess.TimeoutExpired) as error:
                    failures.append(str(error))
                    continue
                if game is not None:
                    raw.write(json.dumps(game, separators=(",", ":")) + "\n")
                    raw.flush()
                    done.add(key(game))
            if failures or time.monotonic() >= deadline:
                for failure in failures:
                    print(failure, file=sys.stderr)
                break
            if (offset // args.workers + 1) % 10 == 0:
                print(f"{args.phase}: {len(done)}/{len(cases)}", file=sys.stderr, flush=True)
    print(f"{args.phase}: {len(done)}/{len(cases)}", file=sys.stderr)
    return int(len(done) != len(cases))


if __name__ == "__main__":
    sys.exit(main())
