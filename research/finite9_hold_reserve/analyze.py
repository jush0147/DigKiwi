#!/usr/bin/env python3
"""Audit matched search budgets and summarize complete finite 9L games."""

import argparse
from collections import Counter
import gzip
import json
from pathlib import Path
from statistics import mean, median
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "full_cheese_9l"))
from audit import audit_game
from summarize import group_stats, intervals, objective, paired_stats

PLAN = json.loads((HERE / "plan.json").read_text())


def branches(turn):
    search, = turn["performance"]["searches"]
    return search["branches"]


def search_counts(games):
    counts = Counter()
    coverage = Counter()
    by_g = Counter()
    resources = {}
    for game in games:
        for turn in game["turns"]:
            b = branches(turn)
            g = turn["before"]["garbage"]
            if g >= 7:
                counts["eligible_g_locks"] += 1
                if b["root_pimc_worlds"]:
                    counts["eligible_pimc_locks"] += 1
                    coverage[b["root_pimc_original_hold_mask"]] += 1
            assert not b["dedicated_endgame"]
            assert b["actual_remaining"] == b["planned_remaining"] == g and turn["added"] == 0
            installed, ahead, confirmed, played = (b[k] for k in (
                "hold_reservation", "hold_reservation_would_win", "hold_reservation_confirmed",
                "hold_reservation_played"))
            assert played <= confirmed <= ahead <= installed
            if installed:
                assert game["variant"] != "base" and g >= 7 and b["root_hold_available"]
                assert b["root_pimc_slots"] >= 2 and b["root_pimc_worlds"] >= 4
                if game["variant"] == "hold_reserve":
                    assert b["root_pimc_original_hold_mask"] in (1, 2)
                by_g[g] += 1
            counts["installed"] += installed
            counts["would_win"] += ahead
            counts["confirmed"] += confirmed
            counts["played"] += played
            counts["slot_worlds"] += b["root_pimc_slots"] * b["root_pimc_worlds"]
            for phase in turn["performance"]["searches"][0]["phases"]:
                resources.setdefault(phase["phase"], Counter()).update({k: phase[k] for k in (
                    "cpu_ns", "placement_simulations", "linear_evals", "mlp_evals")})
    return {"counts": dict(counts), "original_hold_mask": dict(coverage), "installed_by_g": dict(by_g),
            "resources": {p: dict(v) for p, v in resources.items()},
            "median_peak_rss_kib": median(g["peak_rss_kib"] for g in games)}


def matched_prefix(a, b):
    matched = 0
    first_difference = None
    for i, (x, y) in enumerate(zip(a["turns"], b["turns"]), 1):
        assert x["before"] == y["before"]
        p, q = branches(x), branches(y)
        for key in ("actual_remaining", "planned_remaining", "finite_pimc_skip", "known_goal_before_pimc",
                    "root_pimc_worlds", "root_pimc_slots", "root_pimc_original_hold_mask"):
            assert p[key] == q[key], (a["seed"], i, key, p[key], q[key])
        matched += 1
        if x["inputs"] != y["inputs"]:
            assert q["hold_reservation"]
            first_difference = {"lock": i, "garbage": x["before"]["garbage"],
                                "base_inputs": x["inputs"], "challenge_inputs": y["inputs"],
                                "challenger_played": q["hold_reservation_played"]}
            break
        assert x["dug"] == y["dug"] and x["after_empty_hold"] == y["after_empty_hold"]
        if not q["hold_reservation"]:
            assert x["nodes"] == y["nodes"]
    if first_difference is None:
        assert len(a["turns"]) == len(b["turns"]) and a["finish"] == b["finish"]
    return matched, first_difference


def source_rows(phase, input_path):
    read = gzip.open if input_path.suffix == ".gz" else open
    with read(input_path, "rt") as source:
        rows = [json.loads(line) for line in source]
    spec = PLAN["phases"][phase]
    expected = {(task, seed, arm) for task, start in spec["seed_starts"].items()
                for seed in range(start, start + spec["n_per_task"]) for _, _, arm in spec["arms"]}
    by_key = {(r["task"], r["seed"], r["variant"]): r for r in rows}
    assert len(rows) == len(by_key) and by_key.keys() == expected
    for row in rows:
        audit_game(row)
        assert row["profile"] == spec["profiles"][0] and row["reveal"] == spec["reveals"][0]
        assert [row["debt"], row["gate"], row["variant"]] in spec["arms"]
    return spec, by_key


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("phase", choices=PLAN["phases"])
    cli.add_argument("input", type=Path)
    args = cli.parse_args()
    spec, rows = source_rows(args.phase, args.input)
    _, _, candidate = spec["arms"][1]
    result, strata, all_base, all_alt = {}, [], [], []
    for task, start in spec["seed_starts"].items():
        seeds = range(start, start + spec["n_per_task"])
        base = [rows[task, seed, "base"] for seed in seeds]
        alt = [rows[task, seed, candidate] for seed in seeds]
        all_base.extend(base)
        all_alt.extend(alt)
        differences = [objective(b) - objective(a) for a, b in zip(base, alt)]
        matches = [matched_prefix(a, b) for a, b in zip(base, alt)]
        strata.append(differences)
        result[task] = {
            "base": {**group_stats(base, 100, task), **search_counts(base)},
            "treatment": {**group_stats(alt, 100, task), **search_counts(alt)},
            "paired": paired_stats(differences), "matched_observations": sum(n for n, _ in matches),
            "by_seed": {seed: {"delta": d, "first_difference": m[1]} for seed, d, m in zip(seeds, differences, matches)},
        }
    arms = [group_stats(games, 100, "fresh9") for games in (all_base, all_alt)]
    result["pooled"] = {
        "mean": mean(map(mean, strata)), "interval": intervals(strata),
        "cpu_per_lock_ratio": arms[1]["cpu_seconds_per_lock"] / arms[0]["cpu_seconds_per_lock"],
        "cpu_seconds": sum(arm["cpu_seconds"] for arm in arms),
    }
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
