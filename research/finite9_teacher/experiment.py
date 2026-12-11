#!/usr/bin/env python3
"""Run and audit complete finite 9L witness searches and legal continuations."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import gzip
import json
from pathlib import Path
import random
from statistics import mean
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE.parent / "finite9_rank"))
from run import trajectory_queue
from audit import audit_game
from summarize import intervals as interval

PLAN = json.loads((HERE / "plan.json").read_text())
WORLDS = PLAN["discovery_worlds"]
CHECK = PLAN["validation_worlds"]
LOCK_CAP = 45


def cost(fork):
    return len(fork["turns"]) if fork.get("finish") == "finished" else LOCK_CAP + 1


def audit(row):
    assert row["width"] == PLAN["width"] and row["observation"]["garbage"] == 9
    assert len(row["discovery"]) == WORLDS and len(row["validation"]) == CHECK
    streams = {}
    original = row["discovery"][0]["baseline"]["turns"][0]["inputs"]

    def fork(source, suffix, first=None):
        turns = source["turns"]
        if "suffix_seed" in source:
            assert source["suffix_seed"] == suffix
        if not turns:
            assert source.get("status") in {"no_witness", "replay_rejected"}
            return
        assert turns[0]["before"] == row["observation"]
        if first is not None:
            assert turns[0]["inputs"] == first
        serial = row["roll_in"] + turns
        known = streams.setdefault(suffix, {})
        for index, piece in trajectory_queue(serial).items():
            assert known.setdefault(index, piece) == piece
        audit_game({"task": row["task"], "roll_in": row["roll_in"], "turns": turns,
                    "dug": sum(t["dug"] for t in turns), "cap": LOCK_CAP,
                    "finish": source.get("finish", source.get("status"))})

    valid_candidates = set()
    for world in row["discovery"]:
        suffix = world["suffix"]
        assert world["cap"] == min(PLAN["max_teacher_locks"], cost(world["baseline"]) - 1)
        fork(world["baseline"], suffix, original)
        for arm in ("forced", "free"):
            witness = world[arm]
            turns = witness["turns"]
            fork(witness, suffix, original if arm == "forced" else None)
            if witness["status"] == "finished":
                assert 0 < len(turns) <= world["cap"]
                if arm == "free" and turns[0]["inputs"] != original:
                    valid_candidates.add(tuple(turns[0]["inputs"]))
            mark = witness["first_disagreement"]
            if mark is not None and witness["status"] == "finished":
                depth = mark["lock"]
                assert 1 <= depth <= len(turns)
                assert arm != "forced" or depth > 1
                assert mark["legal_first"] != turns[depth - 1]["inputs"]
                for actual, control in zip(turns[:depth - 1], world["baseline"]["turns"]):
                    assert actual["before"] == control["before"] and actual["inputs"] == control["inputs"]

    chosen = row["selected"]
    totals = []
    for candidate in row["candidates"]:
        assert len(candidate["screening"]) == WORLDS
        total = 0
        for evaluation, world in zip(candidate["screening"], row["discovery"]):
            fork(evaluation, world["suffix"], candidate["inputs"])
            total += cost(evaluation)
        totals.append(total)
    proposed = {tuple(c["inputs"]) for c in row["candidates"]}
    assert proposed == valid_candidates and len(proposed) == len(row["candidates"])
    base = sum(cost(w["baseline"]) for w in row["discovery"])
    index = min(range(len(totals)), key=totals.__getitem__, default=None)
    assert chosen == (index if index is not None and totals[index] + PLAN["minimum_screen_gain_total"] <= base else None)
    requested = [w["suffix"] for group in (row["discovery"], row["validation"]) for w in group]
    assert len(set(requested)) == WORLDS + CHECK
    for world in row["validation"]:
        suffix = world["suffix"]
        fork(world["baseline"], suffix, original)
        assert (world["alternate"] is None) == (chosen is None)
        if chosen is not None:
            fork(world["alternate"], suffix, row["candidates"][chosen]["inputs"])


def stage(mark):
    if mark is None:
        return "same_path"
    if mark["sampled"]:
        return "sampled_but_ranked_lower"
    if mark["main_beam"]:
        return "main_beam_not_sampled" if mark["sampled_roots"] else "known_search_ranked_lower"
    return "outside_main_beam" if mark["generated"] else "outside_generated_set"


def experiment(directory, jobs):
    directory.mkdir(parents=True, exist_ok=True)
    cases = [(task, seed) for task, seeds in PLAN["seeds"].items() for seed in seeds]
    random.Random(PLAN["order_seed"]).shuffle(cases)

    def execute(case):
        task, seed = case
        output = directory / f"{task}_{seed}.json"
        if output.exists():
            return
        cpu = PLAN["per_source_cpu_seconds"]
        command = ["prlimit", f"--cpu={cpu}:{cpu + 5}", "--", ROOT / "target/release/examples/full_cheese",
                   "--9l-teacher", task, str(seed)]
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True,
                                timeout=PLAN["per_source_wall_seconds"])
        if result.returncode:
            raise RuntimeError(f"{case} failed ({result.returncode}): {result.stderr.strip()}")
        row = json.loads(result.stdout)
        assert (row["task"], row["seed"]) == case
        audit(row)
        temp = output.with_suffix(".tmp")
        temp.write_text(result.stdout)
        temp.replace(output)

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        for index, _ in enumerate(pool.map(execute, cases), 1):
            if index % 4 == 0:
                print(f"{index}/{len(cases)} complete", flush=True)


def describe(rows):
    cpu = sum(row["cpu_ticks"] for row in rows) / 100
    screen_deltas, holdout_deltas, by_seed = [], [], []
    discoveries = []
    validation_outcomes = {"baseline": Counter(), "intervention": Counter()}
    for row in rows:
        delta = [cost(w["alternate"] or w["baseline"]) - cost(w["baseline"]) for w in row["validation"]]
        for w in row["validation"]:
            validation_outcomes["baseline"][w["baseline"]["finish"]] += 1
            validation_outcomes["intervention"][(w["alternate"] or w["baseline"])["finish"]] += 1
        selected = row["selected"]
        sd = ([cost(a) - cost(b["baseline"]) for a, b in zip(row["candidates"][selected]["screening"], row["discovery"])]
              if selected is not None else [0] * WORLDS)
        holdout_deltas.append(mean(delta))
        screen_deltas.append(mean(sd))
        worlds = []
        for world in row["discovery"]:
            base = cost(world["baseline"])
            free = len(world["free"]["turns"]) if world["free"]["status"] == "finished" else None
            forced = len(world["forced"]["turns"]) if world["forced"]["status"] == "finished" else None
            fixed_best = min(base, forced if forced is not None else base)
            best = min(fixed_best, free if free is not None else base)
            worlds.append({"base": base, "free": free, "forced": forced, "same_first_gain": base - fixed_best,
                           "additional_free_gain": fixed_best - best, "total_gain": base - best,
                           "stages": {k: stage(world[k]["first_disagreement"]) for k in ("free", "forced")
                                      if world[k]["status"] == "finished"}})
        discoveries.extend(worlds)
        by_seed.append({"task": row["task"], "seed": row["seed"], "cpu_seconds": row["cpu_ticks"] / 100,
                        "worlds": worlds, "candidate_count": len(row["candidates"]), "chosen": selected,
                        "screen_deltas": sd, "holdout_deltas": delta})
    chosen_rows = [case for case in by_seed if case["chosen"] is not None]
    free_beats_fixed = sum(w["additional_free_gain"] > 0 for w in discoveries)
    return {
        "sources": len(rows), "cpu_seconds": cpu, "discovery_worlds": len(discoveries),
        "validation_worlds": len(rows) * CHECK,
        "free_witnesses": sum(w["free"] is not None for w in discoveries),
        "forced_witnesses": sum(w["forced"] is not None for w in discoveries),
        "improved_worlds": sum(w["total_gain"] > 0 for w in discoveries),
        "free_additional_gain_worlds": free_beats_fixed,
        "forced_beats_free_worlds": sum(w["forced"] is not None and w["forced"] < (w["free"] or w["base"])
                                        for w in discoveries),
        "replay_rejections": sum(w[arm]["status"] == "replay_rejected" for r in rows for w in r["discovery"]
                                 for arm in ("free", "forced")),
        "same_first_mean_gain": mean(w["same_first_gain"] for w in discoveries),
        "additional_free_mean_gain": mean(w["additional_free_gain"] for w in discoveries),
        "total_mean_gain": mean(w["total_gain"] for w in discoveries),
        "first_disagreement": {name: dict(Counter(w["stages"][name] for w in discoveries if name in w["stages"]))
                               for name in ("free", "forced")},
        "first_disagreement_lock": {name: dict(Counter(w[name]["first_disagreement"]["lock"] for r in rows
                                                       for w in r["discovery"] if w[name]["status"] == "finished"
                                                       and w[name]["first_disagreement"]))
                                    for name in ("free", "forced")},
        "sources_with_alternative": sum(case["candidate_count"] > 0 for case in by_seed),
        "selected_sources": len(chosen_rows),
        "screen_mean_delta": mean(screen_deltas), "holdout_mean_delta": mean(holdout_deltas),
        "holdout_interval_95": interval([holdout_deltas]),
        "holdout_win_tie_loss": [sum(d < 0 for d in holdout_deltas), sum(d == 0 for d in holdout_deltas),
                                 sum(d > 0 for d in holdout_deltas)],
        "selected_holdout_mean_delta": mean(mean(r["holdout_deltas"]) for r in chosen_rows) if chosen_rows else None,
        "validation_outcomes": validation_outcomes,
        "by_seed": by_seed,
    }


def checkpoint(row):
    assert row["seed"] == PLAN["checkpoints"][row["task"]][0] and row["disagreement"]["lock"] == 2
    worlds = row["validation"]
    assert len(worlds) == PLAN["checkpoint_worlds"]
    tails = {w["suffix"] for w in worlds}
    assert len(tails) == len(worlds) and row["originating_suffix"] not in tails
    prefix = [row["first_turn"]]
    deltas, score_pairs = [], []
    start = worlds[0]["baseline"]["turns"][0]["before"]
    for world in worlds:
        known = {}
        for key, first in (("baseline", row["baseline_inputs"]), ("alternate", row["alternate_inputs"])):
            fork = world[key]
            assert fork["suffix_seed"] == world["suffix"]
            assert fork["turns"][0]["before"] == start and fork["turns"][0]["inputs"] == first
            turns = prefix + fork["turns"]
            for index, piece in trajectory_queue(row["roll_in"] + turns).items():
                assert known.setdefault(index, piece) == piece
            audit_game({"task": row["task"], "roll_in": row["roll_in"], "turns": turns,
                        "dug": sum(t["dug"] for t in turns), "cap": LOCK_CAP + 1, "finish": fork["finish"]})
        before, after = (1 + cost(world[key]) for key in ("baseline", "alternate"))
        score_pairs.append([before, after])
        deltas.append(after - before)
    return {"seed": row["seed"], "mean_delta": mean(deltas), "pairs": score_pairs, "deltas": deltas,
            "win_tie_loss": [sum(d < 0 for d in deltas), sum(d == 0 for d in deltas), sum(d > 0 for d in deltas)],
            "stage": stage(row["disagreement"]), "cpu_seconds": row["cpu_ticks"] / 100}


def load(path):
    if path.is_dir():
        return [json.loads(p.read_text()) for p in sorted(path.glob("*.json"))]
    read = gzip.open if path.suffix == ".gz" else open
    with read(path, "rt") as stream:
        return [json.loads(line) for line in stream]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("run", "summarize", "audit", "checkpoints"))
    cli.add_argument("path", type=Path)
    cli.add_argument("--jobs", type=int, choices=range(1, 5), default=4)
    args = cli.parse_args()
    if args.action == "run":
        experiment(args.path, args.jobs)
        return
    rows = load(args.path)
    if args.action == "checkpoints":
        assert len(rows) == len(PLAN["checkpoints"]) and {r["task"] for r in rows} == PLAN["checkpoints"].keys()
        print(json.dumps({row["task"]: checkpoint(row) for row in rows}, indent=2))
        return
    for row in rows:
        audit(row)
    if args.action == "audit":
        print(f"Audited {len(rows)} sources")
        return
    by_key = {(r["task"], r["seed"]): r for r in rows}
    expected = {(task, seed) for task, seeds in PLAN["seeds"].items() for seed in seeds}
    assert len(by_key) == len(rows) and by_key.keys() == expected
    strata = {task: describe([by_key[task, seed] for seed in seeds]) for task, seeds in PLAN["seeds"].items()}
    overall = describe([by_key[task, seed] for task, seeds in PLAN["seeds"].items() for seed in seeds])
    overall["holdout_interval_95"] = interval([[mean(r["holdout_deltas"]) for r in group["by_seed"]]
                                               for group in strata.values()])
    del overall["by_seed"]
    print(json.dumps({"all": overall, **strata}, indent=2))


if __name__ == "__main__":
    main()
