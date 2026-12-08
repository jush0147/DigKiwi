#!/usr/bin/env python3
"""Summarize complete paired seeds from the per-game JSONL traces."""

import argparse
from collections import Counter, defaultdict
import gzip
import json
from math import comb
from pathlib import Path
import random
from statistics import mean, median


def turns_to(game, lines):
    dug = 0
    for index, turn in enumerate(game["turns"], 1):
        dug += turn["dug"]
        if dug >= lines:
            return index
    return game["cap"] + 1


def ordinary_lines(game):
    return sum(turn["lines"] - turn["dug"] for turn in game["turns"])


def final_cells(game):
    return game["turns"][-1]["ordinary_cells_after"] if game["turns"] else 0


def first_different_lock(control, candidate):
    for index, (a, b) in enumerate(zip(control["turns"], candidate["turns"]), 1):
        if a["inputs"] != b["inputs"]:
            return index
    return None


def objective(game):
    if game["finish"] == "finished":
        return len(game["turns"])
    return game["cap"] + 1


def intervals(groups):
    rng = random.Random(470801)
    resamples = sorted(
        mean(mean(rng.choices(group, k=len(group))) for group in groups)
        for _ in range(10000)
    )
    return [resamples[250], resamples[9749]]


def changes(pairs, score):
    return [score(candidate) - score(control) for control, candidate in pairs]


def paired_stats(delta):
    wins = sum(d < 0 for d in delta)
    losses = sum(d > 0 for d in delta)
    discordant = wins + losses
    return {
        "mean": mean(delta), "median": median(delta), "interval_95": intervals([delta]),
        "win_tie_loss": [wins, len(delta) - discordant, losses],
        "sign_p_two_sided": min(1.0, sum(comb(discordant, k) for k in range(min(wins, losses) + 1))
                                * 2 / (2 ** discordant)),
    }


def cpu_per_lock(games, hz):
    return sum(g["cpu_ticks"] for g in games) / hz / sum(len(g["turns"]) for g in games)


def observed_geometry(games, task):
    # Restrict the 100L context comparison to states with refill still available.
    turns = [
        turn for game in games for turn in game["turns"]
        if task != "100" or turn["before"]["spawned"] < 100
    ]
    heights = Counter(
        len(turn["before"]["board_bottom_up"]) - 9 for turn in turns
        if turn["before"]["garbage"] == 9
    )
    return {
        "visible_garbage_before_lock": dict(sorted(Counter(
            turn["before"]["garbage"] for turn in turns
        ).items())),
        "cap_height_when_nine_visible": dict(sorted(heights.items())),
        "locks_with_refill": sum(turn["added"] > 0 for turn in turns),
    }


def group_stats(games, hz, task):
    counts = [len(g["turns"]) for g in games if g["finish"] == "finished"]
    thresholds = [161, 170, 175, 180, 185] if task == "100" else [9, 10, 11, 12, 13, 14]
    return {
        "n": len(games),
        "outcomes": dict(Counter(g["finish"] for g in games)),
        "score_histogram": dict(sorted(Counter(counts).items())),
        "complete_mean": mean(counts) if counts else None,
        "complete_median": median(counts) if counts else None,
        "tail_cumulative": {n: sum(value <= n for value in counts) for n in thresholds},
        "cpu_seconds": sum(g["cpu_ticks"] for g in games) / hz,
        "cpu_seconds_per_lock": cpu_per_lock(games, hz),
        "observed_geometry": observed_geometry(games, task),
        "average_ordinary_lines": mean(map(ordinary_lines, games)),
        "average_final_cells": mean(map(final_cells, games)),
        "search_nodes": sum(t["nodes"] for g in games for t in g["turns"]),
        "empty_holds": sum(bool(t["after_empty_hold"]) for g in games for t in g["turns"]),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path, nargs="+")
    parser.add_argument("--hz", type=int, default=100)
    args = parser.parse_args()
    groups = defaultdict(dict)
    for path in args.inputs:
        read = gzip.open if path.suffix == ".gz" else open
        with read(path, "rt") as source:
            for line in source:
                game = json.loads(line)
                group = groups[(game["task"], game["profile"], game["reveal"], game["gate"], game["debt"], game.get("variant", "base"))]
                if game["seed"] in group:
                    raise ValueError(f"Duplicate result for {game['seed']} in {path}")
                group[game["seed"]] = game

    result = {}
    pooled = defaultdict(dict)
    for (task, profile, reveal, gate, debt, variant), group in sorted(groups.items()):
        stats = group_stats(list(group.values()), args.hz, task)
        if debt != 0 or variant != "base":
            baseline = groups[task, profile, reveal, 1, 0, "base"]
            common = sorted(group.keys() & baseline.keys())
            pairs = [(baseline[seed], group[seed]) for seed in common]
            if pairs:
                delta = changes(pairs, objective)
                controls, candidates = zip(*pairs)
                first_changes = [first_different_lock(a, b) for a, b in pairs]
                first_changes = [lock for lock in first_changes if lock is not None]
                stats["pairs"] = {
                    "n": len(pairs),
                    "score": paired_stats(delta),
                    "cpu_per_lock_ratio": cpu_per_lock(candidates, args.hz) / cpu_per_lock(controls, args.hz),
                    "through": {n: mean(changes(pairs, lambda g: turns_to(g, n)))
                                for n in ([9, 25, 50, 75, 91, 100] if task == "100" else [3, 6, 9])},
                    "seed_deltas": dict(zip(common, delta)),
                    "games_with_changed_inputs": len(first_changes),
                    "median_first_changed_lock": median(first_changes) if first_changes else None,
                    "ordinary_line_delta": mean(changes(pairs, ordinary_lines)),
                    "final_cell_delta": mean(changes(pairs, final_cells)),
                }
                if task != "100":
                    pooled[(profile, reveal, gate, debt, variant)][task] = delta
        result[f"{task}/{profile}/{reveal}/{gate}/{debt}/{variant}"] = stats

    for key, strata in sorted(pooled.items()):
        if len(strata) == 2:
            delta_groups = list(strata.values())
            result["pooled/" + "/".join(map(str, key))] = {
                "mean": mean(map(mean, delta_groups)),
                "interval_95": intervals(delta_groups),
            }
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
