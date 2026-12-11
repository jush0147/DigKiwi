#!/usr/bin/env python3
"""Summarize fixed paired games without selecting a different head."""

import argparse
from collections import Counter
import json
import random
from pathlib import Path
from statistics import mean, median

from fit import rows_at
from run import PLAN, audited_game


def interval(groups):
    rng = random.Random(141027)
    distribution = sorted(
        mean(mean(rng.choices(group, k=len(group))) for group in groups)
        for _ in range(10000)
    )
    return [distribution[250], distribution[9749]]


def through(game, target):
    total = 0
    for lock, turn in enumerate(game["turns"], 1):
        total += turn["dug"]
        if total >= target:
            return lock
    return game["cap"] + 1


def score(game):
    return len(game["turns"]) if game["finish"] == "finished" else game["cap"] + 1


def describe(rows):
    scores = [len(g["turns"]) for g in rows if g["finish"] == "finished"]
    turns = [t for g in rows for t in g["turns"]]
    chosen = [(i, t) for g in rows for i, t in enumerate(g["turns"], 1)
              if t.get("rerank", {}).get("chosen_rank", 0) > 0]
    cpu = sum(g["cpu_ticks"] for g in rows) / 100
    tails = (161, 170, 175, 180, 185, 190) if rows[0]["task"] == "100" else (10, 11, 12, 13, 14, 15)
    result = {
        "n": len(rows), "outcomes": dict(Counter(row["finish"] for row in rows)),
        "complete_scores": dict(sorted(Counter(scores).items())),
        "complete_mean": mean(scores) if scores else None,
        "complete_median": median(scores) if scores else None,
        "tail_le": {n: sum(v <= n for v in scores) for n in tails},
        "cpu_seconds": cpu, "cpu_seconds_per_lock": cpu / len(turns),
        "nodes": sum(t["nodes"] for t in turns),
        "logged_reranks": sum("rerank" in t for t in turns),
        "changed_decisions": len(chosen),
        "changed_at_visible_g": dict(sorted(Counter(t["before"]["garbage"] for _, t in chosen).items())),
        "changed_at_lock_median": median(i for i, _ in chosen) if chosen else None,
    }

    if turns and "performance" in turns[0]:
        phases = {}
        for t in turns:
            for search in t["performance"]["searches"]:
                for phase in search["phases"]:
                    totals = phases.setdefault(phase["phase"], Counter())
                    totals.update({k: phase[k] for k in
                                   ("cpu_ns", "placement_simulations", "feature_extractions",
                                    "linear_evals", "mlp_evals")})
        result["peak_rss_kib_median"] = median(g["peak_rss_kib"] for g in rows)
        result["search_phases"] = {k: dict(v) for k, v in phases.items()}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("heldout9", "heldout9_h10", "formal100"))
    parser.add_argument("inputs", nargs="+", type=Path)
    args = parser.parse_args()
    expected = PLAN["modes"][args.mode]
    games = {}
    for path in args.inputs:
        for row in rows_at(path):
            arm = "head" if row.get("finite9_head") else "base"
            key = row["task"], row["seed"], arm
            assert key not in games and row["seed"] in expected[row["task"]]
            audited_game(row)
            games[key] = row

    output = {}
    groups = []
    for task, seeds in expected.items():
        left = {seed: games[task, seed, "base"] for seed in seeds if (task, seed, "base") in games}
        right = {seed: games[task, seed, "head"] for seed in seeds if (task, seed, "head") in games}
        pairs = [(left[seed], right[seed]) for seed in seeds if seed in left and seed in right]
        if not pairs:
            continue
        for a, b in pairs:
            assert a["turns"][0]["before"] == b["turns"][0]["before"]
        delta = [score(b) - score(a) for a, b in pairs]
        groups.append(delta)
        checkpoints = (9, 25, 50, 75, 91, 100) if task == "100" else (3, 6, 9)
        output[task] = {
            "pairs": len(pairs), "planned_pairs": len(seeds),
            "base": describe(list(left.values())), "head": describe(list(right.values())),
            "delta": {
                "mean": mean(delta), "interval_95": interval([delta]),
                "win_tie_loss": [sum(d < 0 for d in delta), sum(d == 0 for d in delta), sum(d > 0 for d in delta)],
                "by_seed": {a["seed"]: d for (a, _), d in zip(pairs, delta)},
                "through": {n: mean(through(b, n) - through(a, n) for a, b in pairs) for n in checkpoints},
                "cpu_per_lock_ratio": median((b["cpu_ticks"] / len(b["turns"])) /
                                             (a["cpu_ticks"] / len(a["turns"])) for a,b in pairs),
                "cpu_per_game_ratio": median(b["cpu_ticks"] / a["cpu_ticks"] for a,b in pairs),
            },
        }
    if args.mode.startswith("heldout9") and len(groups) == 2:
        output["pooled"] = {"mean": mean(map(mean, groups)), "interval_95": interval(groups)}
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
