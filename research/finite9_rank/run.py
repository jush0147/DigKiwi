#!/usr/bin/env python3
"""Run bounded whole-task label collection or paired games for the frozen head."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import random
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE.parent / "full_cheese_9l"))
from audit import audit_game

PLAN = json.loads((HERE / "plan.json").read_text())
BINARY = ROOT / PLAN["binary"]


def audited_game(game):
    audit_game(game)
    for turn in game["turns"]:
        decision = turn.get("rerank")
        if decision is not None:
            assert turn["before"]["garbage"] >= 5
            if game["profile"] == "formal" and game["task"] == "100":
                assert turn["before"]["spawned"] < 100
            scores = decision["predicted_deltas"]
            assert 1 <= len(scores) <= 3 and scores[0] == 0
            chosen = decision["chosen_rank"]
            assert 0 <= chosen < len(scores)
            if chosen:
                assert scores[chosen] == min(scores)


def trajectory_queue(turns):
    known = {}
    for turn in turns:
        for obs in (turn["before"], turn.get("after_empty_hold")):
            if obs is None:
                continue
            preview = obs["current_and_next_five"]
            for number, piece in enumerate(preview, obs["revealed"] - len(preview)):
                assert known.setdefault(number, piece) == piece
    return known


def audit_labels(row, worlds, max_candidates=3):
    labels = row["labels"]
    if not labels:
        return
    assert 2 <= len(labels) <= max_candidates and row["remaining"] >= 5
    first_suffixes = [fork["suffix_seed"] for fork in labels[0]["rollouts"]]
    assert len(first_suffixes) == len(set(first_suffixes)) == worlds
    common_streams = [{} for _ in range(worlds)]
    for label in labels:
        assert len(label["features"]) == len(row["columns"])
        assert len(label["costs"]) == len(label["rollouts"]) == worlds
        for i, (cost, fork) in enumerate(zip(label["costs"], label["rollouts"])):
            assert fork["suffix_seed"] == first_suffixes[i]
            assert cost == (len(fork["turns"]) if fork["finish"] == "finished" else 46)
            assert fork["turns"][0]["before"] == row["observation"]
            assert fork["turns"][0]["inputs"] == label["inputs"]
            turns = row["prefix"] + fork["turns"]
            dug = sum(turn["dug"] for turn in turns)
            audit_game({
                "task": row["task"], "roll_in": row["roll_in"], "turns": turns,
                "dug": dug, "finish": fork["finish"], "cap": len(row["prefix"]) + 45,
            })
            for number, piece in trajectory_queue(turns).items():
                assert common_streams[i].setdefault(number, piece) == piece


def run_case(phase, output, task, seed, arm, head):
    path = output / f"{task}_{seed}_{arm}.json"
    worlds = PLAN["worlds"].get(phase)
    if path.exists():
        return json.loads(path.read_text())
    if worlds:
        argv = ["--rank-collect", task, str(seed), str(worlds)]
        if phase in {"outside", "diverse"}:
            argv.append(phase)
    else:
        argv = ["--rank-play", task, str(seed), PLAN["search"][phase], "base" if arm == "base" else str(head)]
    cpu = PLAN["job_cpu_seconds"][phase]
    cmd = ["prlimit", f"--cpu={cpu}:{cpu + 5}", "--", str(BINARY), *argv]
    run = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=PLAN["job_wall_seconds"][phase])
    if run.returncode:
        raise RuntimeError(f"{task} {seed} {arm} exit {run.returncode}: {run.stderr.strip()}")
    row = json.loads(run.stdout)
    assert (row["task"], row["seed"]) == (task, seed)
    if worlds:
        audit_labels(row, worlds, max_candidates=5 if phase == "diverse" else 3)
    else:
        audited_game(row)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(run.stdout)
    temporary.replace(path)
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=PLAN["modes"])
    parser.add_argument("output", type=Path)
    parser.add_argument("--head", type=Path)
    parser.add_argument("--only-base", action="store_true")
    parser.add_argument("--seed", type=int)
    parser.add_argument("--jobs", type=int, choices=range(1, 5), default=4)
    args = parser.parse_args()
    collect = args.phase in PLAN["worlds"]
    if not (collect or args.only_base or args.head):
        parser.error("--head is required for paired play")
    args.output.mkdir(parents=True, exist_ok=True)
    arms = ("labels",) if collect else ("base",) if args.only_base else ("base", "head")
    jobs = [(task, seed, arm)
            for task, seeds in PLAN["modes"][args.phase].items()
            for seed in seeds if args.seed is None or args.seed == seed
            for arm in arms]
    assert jobs
    random.Random(PLAN["order_seed"]).shuffle(jobs)
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        for count, row in enumerate(pool.map(
            lambda job: run_case(args.phase, args.output, *job, args.head.resolve() if args.head else None), jobs
        ), 1):
            if count % 8 == 0 or len(jobs) <= 8 or count == len(jobs):
                print(f"{args.phase} {count}/{len(jobs)} {row['task']} {row['seed']}", flush=True)


if __name__ == "__main__":
    main()
