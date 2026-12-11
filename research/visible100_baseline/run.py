#!/usr/bin/env python3
"""Run the frozen zero-training 100L comparison with resumable per-game traces."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import random
import signal
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE.parent / "full_cheese_9l"))
from audit import audit_game

PLAN = json.loads((HERE / "plan.json").read_text())
BINARY = ROOT / PLAN["binary"]
ARMS = ("A", "B", "C")


def audit_branches(game):
    scope = game["scope"]
    remaining = 100
    for turn in game["turns"]:
        searches = turn["performance"]["searches"]
        g = turn["before"]["garbage"]
        genuine = 0 < g == remaining <= 9
        dedicated = genuine or (scope == "C" and 0 < g <= 9)
        replanned = game["reveal"] == "adaptive" and bool(turn["after_empty_hold"])
        assert len(searches) == 1 + replanned
        for index, search in enumerate(searches):
            b = search["branches"]
            if "root_hold_available" in b:
                assert b["root_hold_available"] == (index == 0)
            assert b["actual_remaining"] == remaining
            assert b["planned_remaining"] == (remaining if scope == "A" else g)
            assert b["branch_remaining"] == (g if scope == "C" else remaining)
            assert b["refill_forecast"] == (scope == "A")
            assert b["dedicated_endgame"] == dedicated
            assert b["wide_endgame"] == dedicated
            assert b["beam_width"] == (360 if dedicated else 80)
            if scope != "A":
                assert b["garbage_worlds"] == 0
                assert sum(p["features_with_unspawned"] for p in search["phases"]) == 0
            if not dedicated:
                assert not b["finite_pimc_skip"] and not b["final_piece_probe"]
            if b["root_pimc_worlds"]:
                assert not dedicated and not b["known_goal_before_pimc"]
            if dedicated:
                assert any(p["phase"] == "endgame_known" and p["cpu_ns"] > 0 for p in search["phases"])
        remaining -= turn["dug"]
    assert remaining == 100 - game["dug"]


def validate(game):
    audit_game(game)
    audit_branches(game)


def run(output, arm, seed, reveal):
    trace = output / f"{arm}_{seed}.json"
    log = trace.with_suffix(".log")
    if trace.exists():
        game = json.loads(trace.read_text())
        assert (game["scope"], game["seed"]) == (arm, seed)
        if "turns" in game:
            assert game["reveal"] == reveal
            validate(game)
        return game

    print(f"start {arm} {seed}", flush=True)
    cpu = PLAN["cpu_seconds_per_game"]
    cmd = ["prlimit", f"--cpu={cpu}:{cpu + 5}", "--", str(BINARY),
           "--visible100", arm, str(seed), str(PLAN["piece_cap"]), reveal]
    with log.open("w") as notes:
        try:
            result = subprocess.run(cmd, cwd=ROOT, stdout=subprocess.PIPE,
                                    stderr=notes, text=True, timeout=PLAN["wall_seconds_per_game"])
        except subprocess.TimeoutExpired:
            status = "wall_limit"
            result = None
    if result is None or result.returncode == -signal.SIGXCPU:
        game = {"scope": arm, "seed": seed, "finish": "cpu_limit" if result else status,
                "cap": PLAN["piece_cap"], "reveal": reveal, "progress": log.read_text().splitlines()}
    elif result.returncode != 0:
        raise RuntimeError(f"{arm} {seed} failed (exit {result.returncode}): {log.read_text()}")
    else:
        game = json.loads(result.stdout)
        assert (game["scope"], game["seed"], game["cap"]) == (arm, seed, PLAN["piece_cap"])
        assert game["reveal"] == reveal
        validate(game)
    temp = trace.with_suffix(".tmp")
    temp.write_text(json.dumps(game, separators=(",", ":")) + "\n")
    temp.replace(trace)
    print(f"end {arm} {seed} {game['finish']} {len(game.get('turns', []))}", flush=True)
    return game


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--reveal", choices=("atomic", "adaptive"), default="atomic")
    parser.add_argument("--jobs", type=int, default=4, choices=range(1, 5))
    parser.add_argument("--seed", type=int, action="append", choices=PLAN["seeds"])
    parser.add_argument("--pilot", type=Path, help="Validate saved 12-lock A/B/C pilot before launch")
    args = parser.parse_args()
    if args.pilot:
        for arm in ARMS:
            game = json.loads((args.pilot / f"{arm}.json").read_text())
            assert game["scope"] == arm and len(game["turns"]) == 12
            validate(game)
        print("pilot trajectory and branch audit passed", flush=True)
    args.output.mkdir(parents=True, exist_ok=True)
    cases = [(arm, seed) for seed in dict.fromkeys(args.seed or PLAN["seeds"]) for arm in ARMS]
    random.Random(PLAN["order_seed"]).shuffle(cases)
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        for _ in pool.map(lambda pair: run(args.output, *pair, args.reveal), cases):
            pass


if __name__ == "__main__":
    main()
