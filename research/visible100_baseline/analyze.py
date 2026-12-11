#!/usr/bin/env python3
"""Audit and summarize zero-training experiments and fixed-observation probes."""

import argparse
from collections import Counter, defaultdict
import gzip
from itertools import groupby
import json
from math import comb
from pathlib import Path
import random
from statistics import mean, median

from run import ARMS, PLAN, validate

WORK = ("placement_simulations", "feature_extractions", "linear_evals",
        "mlp_evals", "features_with_unspawned")
EVENTS = ("dedicated_endgame", "wide_endgame", "final_piece_probe", "known_goal_before_pimc",
          "finite_pimc_skip", "root_pimc_worlds", "garbage_worlds", "endgame_worlds")
THRESHOLDS = (161, 165, 170, 175, 180, 185, 190, 200)


def percentile(values, fraction):
    values = sorted(values)
    position = fraction * (len(values) - 1)
    left = int(position)
    return values[left] + (values[min(left + 1, len(values) - 1)] - values[left]) * (position - left)


def read_lines(path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt") as source:
        return [json.loads(line) for line in source if line.strip()]


def interval(values):
    rng = random.Random(12249301)
    distribution = sorted(mean(rng.choices(values, k=len(values))) for _ in range(20000))
    return [distribution[500], distribution[19499]]


def turn_record(turn):
    obs = turn["before"]
    g = obs["garbage"]
    return (g, obs["spawned"] == 100, turn)


def performance(turns):
    n = len(turns)
    cpu = [t["performance"]["cpu_ns"] / 1e9 for t in turns]
    stages = defaultdict(Counter)
    events = Counter()
    for turn in turns:
        for search in turn["performance"]["searches"]:
            events.update({key: int(bool(search["branches"][key])) for key in EVENTS})
            for phase in search["phases"]:
                stages[phase["phase"]].update({key: phase[key] for key in ("cpu_ns", *WORK)})
    return {
        "locks": n,
        "cpu_seconds_per_lock": mean(cpu),
        "cpu_seconds_lock_p10_p50_p90": [percentile(cpu, p) for p in (.1, .5, .9)],
        "reported_nodes": sum(t["nodes"] for t in turns),
        "model_and_placement_work": {key: sum(x[key] for x in stages.values()) for key in WORK},
        "search_calls": sum(len(t["performance"]["searches"]) for t in turns),
        "branch_searches": dict(events),
        "phases": {label: {**{key: phase[key] for key in WORK}, "cpu_seconds": phase["cpu_ns"] / 1e9}
                   for label, phase in stages.items()},
    }


def checkpoint(game, lines):
    accumulated = 0
    for i, turn in enumerate(game.get("turns", []), 1):
        accumulated += turn["dug"]
        if accumulated >= lines:
            return i
    return None


def non_dig(game):
    return sum(turn["dug"] == 0 for turn in game["turns"])


def first_changed_input(a, b):
    for index, (left, right) in enumerate(zip(a["turns"], b["turns"]), 1):
        if left["inputs"] != right["inputs"]:
            assert left["before"] == right["before"]
            return {"lock": index, "visible": left["before"]["garbage"]}
    return None


def normal_clears(game):
    return sum(turn["lines"] - turn["dug"] for turn in game["turns"])


def analyze_arm(games, hz):
    traces = [g for g in games if "turns" in g]
    ordered = [len(g["turns"]) for g in traces if g["finish"] == "finished"]
    records = [turn_record(turn) for g in traces for turn in g["turns"]]
    mid = [(g, t) for g, end, t in records if not end]
    # Sort by the group key only; the raw turn dictionaries are not orderable.
    logs = {}
    for g, group in groupby(sorted(mid, key=lambda row: row[0]), key=lambda row: row[0]):
        turns = [t for _, t in group]
        entry = performance(turns)
        entry["non_dig_locks"] = sum(t["dug"] == 0 for t in turns)
        entry["refill_locks"] = sum(t["added"] > 0 for t in turns)
        entry["average_cap_height"] = mean(len(t["before"]["board_bottom_up"]) - g for t in turns)
        logs[g] = entry
    end_turns = [turn for _, end, turn in records if end]
    return {
        "games": len(games),
        "outcomes": dict(Counter(g["finish"] for g in games)),
        "score_distribution": dict(sorted(Counter(ordered).items())),
        "score_mean": mean(ordered) if ordered else None,
        "score_median": median(ordered) if ordered else None,
        "tail_le": {n: sum(k <= n for k in ordered) for n in THRESHOLDS},
        "cpu_seconds_per_game": {g["seed"]: g["cpu_ticks"] / hz for g in traces},
        "peak_rss_kib_per_game": {g["seed"]: g["peak_rss_kib"] for g in traces},
        "nondig_locks_per_game": {g["seed"]: non_dig(g) for g in traces},
        "ordinary_clears_per_game": {g["seed"]: normal_clears(g) for g in traces},
        "all_locks": performance([turn for _, _, turn in records]) if records else None,
        "midgame_by_visible": logs,
        "endgame": performance(end_turns) if end_turns else None,
    }


def compare(pairs, hz):
    both_finished = [(a, b) for a, b in pairs if a["finish"] == b["finish"] == "finished"]
    out = {"n": len(pairs), "both_finished": len(both_finished)}
    both_traced = [(a, b) for a, b in pairs if "turns" in a and "turns" in b]
    if both_traced:
        for a, b in both_traced:
            if a["turns"] and b["turns"]:
                assert a["turns"][0]["before"] == b["turns"][0]["before"]
        out["first_changed_input_by_seed"] = {
            a["seed"]: first_changed_input(a, b) for a, b in both_traced
        }
        ratios = {
            a["seed"]: {
                "game_cpu": b["cpu_ticks"] / a["cpu_ticks"],
                "cpu_per_lock": (b["cpu_ticks"] / len(b["turns"])) / (a["cpu_ticks"] / len(a["turns"])),
                "peak_rss": b["peak_rss_kib"] / a["peak_rss_kib"],
                "control_cpu_seconds": a["cpu_ticks"] / hz,
                "candidate_cpu_seconds": b["cpu_ticks"] / hz,
            }
            for a, b in both_traced if a["turns"] and b["turns"] and a["cpu_ticks"]
        }
        if ratios:
            out["ratios_by_seed"] = ratios
            out["median_ratio"] = {key: median(r[key] for r in ratios.values())
                                   for key in ("game_cpu", "cpu_per_lock", "peak_rss")}
    if both_finished:
        delta = {a["seed"]: len(b["turns"]) - len(a["turns"]) for a, b in both_finished}
        values = list(delta.values())
        wins = sum(x < 0 for x in values)
        losses = sum(x > 0 for x in values)
        discordant = wins + losses
        out.update(score_delta=delta, mean=mean(values), median=median(values),
                   interval_95=interval(values), win_tie_loss=[wins, len(values) - discordant, losses],
                   sign_p=min(1.0, 2 * sum(comb(discordant, j) for j in range(min(wins, losses) + 1))
                              / (2 ** discordant)),
                   cumulative_deltas={
                       n: mean(checkpoint(b, n) - checkpoint(a, n) for a, b in both_finished)
                       for n in (9, 25, 50, 75, 91, 100)
                   },
                   nondig_delta=mean(non_dig(b) - non_dig(a) for a, b in both_finished),
                   ordinary_clear_delta=mean(normal_clears(b) - normal_clears(a) for a, b in both_finished))
    return out


def probe_summary(probes):
    ordered = defaultdict(dict)
    for probe in probes:
        assert probe["scope"] not in ordered[probe["id"]]
        ordered[probe["id"]][probe["scope"]] = probe
    table = defaultdict(Counter)
    for key, matches in ordered.items():
        assert set(matches) == set(ARMS)
        visible = matches["A"]["visible"]
        if key.startswith("invariance-"):
            for scope in ("B", "C"):
                original = ordered[key.removeprefix("invariance-")][scope]
                alternative = matches[scope]
                assert original["action"] == alternative["action"] and original["nodes"] == alternative["nodes"]
                for x, y in zip(original["search"]["phases"], alternative["search"]["phases"]):
                    assert all(x[k] == y[k] for k in WORK)
                assert original["search"]["branches"]["dedicated_endgame"] == alternative["search"]["branches"]["dedicated_endgame"]
            continue
        if key.startswith("endgame-"):
            assert matches["A"]["action"] == matches["B"]["action"] == matches["C"]["action"]
            continue
        table[visible].update({
            "states": 1,
            "A_to_B_different": int(matches["A"]["action"] != matches["B"]["action"]),
            "B_to_C_different": int(matches["B"]["action"] != matches["C"]["action"]),
            "A_root_pimc": int(bool(matches["A"]["search"]["branches"]["root_pimc_worlds"])),
            "B_root_pimc": int(bool(matches["B"]["search"]["branches"]["root_pimc_worlds"])),
        })
    return dict(sorted(table.items()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("games", nargs="+", type=Path)
    parser.add_argument("--probes", type=Path)
    parser.add_argument("--hz", type=int, default=100)
    args = parser.parse_args()
    games = {}
    legality = Counter()
    for path in args.games:
        for game in read_lines(path):
            key = game["scope"], game["seed"]
            assert key not in games and key[0] in ARMS and key[1] in PLAN["seeds"]
            games[key] = game
            if "turns" in game:
                validate(game)
                legality.update(games=1, locks=len(game["turns"]),
                                rotations_180=sum(t["inputs"].count("Rot180") for t in game["turns"]),
                                empty_holds=sum(bool(t["after_empty_hold"]) for t in game["turns"]))
    result = {"validation": dict(legality), "scopes": {}, "comparisons": {}}
    for arm in ARMS:
        rows = [game for (scope, _), game in games.items() if scope == arm]
        if rows:
            result["scopes"][arm] = analyze_arm(rows, args.hz)
    for a, b in (("A", "B"), ("B", "C"), ("A", "C")):
        pairs = [(games[a, seed], games[b, seed]) for seed in PLAN["seeds"]
                 if (a, seed) in games and (b, seed) in games]
        result["comparisons"][f"{b}-{a}"] = compare(pairs, args.hz)
    if args.probes:
        result["fixed_observation_probes"] = probe_summary(read_lines(args.probes))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
