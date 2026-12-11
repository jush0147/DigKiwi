#!/usr/bin/env python3
"""Compare first moves chosen on one set of suffixes on a second set."""

import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import mean

from analyze import interval
from fit import rows_at
from run import PLAN, audit_labels


SETS = {
    "ordinal": ("base", "rank2", "rank3"),
    "diverse": ("base", "opposite_hold", "open_columns"),
}
MODE = "diverse"
WORLDS = PLAN["worlds"][MODE]
SCREEN = PLAN["diverse_protocol"]["screen_worlds"]
MIN_GAIN = round(PLAN["diverse_protocol"]["minimum_screen_gain"] * SCREEN)


def difference(candidate, base):
    return [n - b for n, b in zip(candidate["costs"], base["costs"])]


def decision(rows, names):
    base = rows["base"]
    options = {name: difference(rows[name], base) for name in names if name in rows}
    selected = min(options, key=lambda name: sum(options[name][:SCREEN]))
    if sum(options[selected][:SCREEN]) > -MIN_GAIN:
        selected = "base"
    screen, audit = options[selected][:SCREEN], options[selected][SCREEN:]
    return {
        "choice": selected,
        "screen_deltas": screen,
        "audit_deltas": audit,
        "audit_hindsight": min(mean(d[SCREEN:]) for d in options.values()),
    }


def case(row):
    audit_labels(row, WORLDS, max_candidates=5)
    assert row["remaining"] == row["observation"]["garbage"] == 9 and not row["prefix"]
    rows = {label["proposal"]: label for label in row["labels"]}
    assert len(rows) == len(row["labels"]) and set(rows) <= set(SETS["ordinal"] + SETS["diverse"])
    result = {"seed": row["seed"], "cpu_seconds": row["cpu_ticks"] / 100, "candidates": {}}
    if not rows:
        return result
    base = rows["base"]
    for name, label in rows.items():
        if name in {"opposite_hold", "open_columns"}:
            changed_hold = (label["inputs"][0] == "Hold") != (base["inputs"][0] == "Hold")
            assert changed_hold == (name == "opposite_hold")
        result["candidates"][name] = {
            "piece": label["piece"],
            "inputs": label["inputs"],
            "cost": label["costs"],
            "delta": difference(label, base),
            "ordinary_lines": [sum(t["lines"] - t["dug"] for t in fork["turns"]) for fork in label["rollouts"]],
            "residual_cells": [fork["turns"][-1]["ordinary_cells_after"] for fork in label["rollouts"]],
            "finish": [fork["finish"] for fork in label["rollouts"]],
        }
    result["decisions"] = {key: decision(rows, names) for key, names in SETS.items()}
    return result


def describe(cases):
    comparable = [c for c in cases if c["candidates"]]
    summary = {
        "sources": len(cases),
        "comparable_sources": len(comparable),
        "candidate_counts": dict(Counter(key for c in cases for key in c["candidates"])),
        "finish": dict(Counter(status for c in cases for v in c["candidates"].values() for status in v["finish"])),
        "cpu_seconds": sum(c["cpu_seconds"] for c in cases),
    }
    if not comparable:
        return summary
    summary["base_audit_mean_cost"] = mean(
        v for c in comparable for v in c["candidates"]["base"]["cost"][SCREEN:]
    )
    for key in SETS:
        selected = [c["decisions"][key] for c in comparable]
        differences = [mean(d["audit_deltas"]) for d in selected]
        summary[key] = {
            "choices": dict(Counter(d["choice"] for d in selected)),
            "screen_mean_delta": mean(mean(d["screen_deltas"]) for d in selected),
            "audit_mean_delta": mean(differences),
            "audit_paired_interval_95": interval([differences]),
            "audit_source_win_tie_loss": [sum(d < 0 for d in differences), sum(d == 0 for d in differences),
                                          sum(d > 0 for d in differences)],
            "audit_hindsight_delta": mean(d["audit_hindsight"] for d in selected),
        }
    change = [mean(c["decisions"]["diverse"]["audit_deltas"]) - mean(c["decisions"]["ordinal"]["audit_deltas"])
              for c in comparable]
    summary["diverse_minus_ordinal"] = {"audit_mean_delta": mean(change), "audit_paired_interval_95": interval([change])}
    return summary


def confirm(row, original):
    audit_labels(row, 8)
    assert row["observation"] == original["observation"]
    prior = {label["proposal"]: label for label in original["labels"]}
    base, alternate = row["labels"]
    assert [base["proposal"], alternate["proposal"]] == ["base", "opposite_hold"]
    for label in (base, alternate):
        old = prior[label["proposal"]]
        assert (label["piece"], label["inputs"]) == (old["piece"], old["inputs"])
        assert not ({r["suffix_seed"] for r in label["rollouts"]} & {r["suffix_seed"] for r in old["rollouts"]})
    deltas = difference(alternate, base)
    return {
        "seed": row["seed"],
        "base_inputs": base["inputs"], "opposite_inputs": alternate["inputs"],
        "base_piece": base["piece"], "opposite_piece": alternate["piece"],
        "base_costs": base["costs"], "opposite_costs": alternate["costs"],
        "deltas": deltas, "mean_delta": mean(deltas),
        "win_tie_loss": [sum(d < 0 for d in deltas), sum(d == 0 for d in deltas), sum(d > 0 for d in deltas)],
        "cpu_seconds": row["cpu_ticks"] / 100,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--confirmation", type=Path)
    args = parser.parse_args()
    raw = rows_at(args.source)
    rows = {(row["task"], row["seed"]): row for row in raw}
    expected = {(task, seed) for task, seeds in PLAN["modes"][MODE].items() for seed in seeds}
    assert len(raw) == len(rows) and rows.keys() == expected
    cases = {task: [case(rows[task, seed]) for seed in seeds] for task, seeds in PLAN["modes"][MODE].items()}
    result = {"all": describe([c for stratum in cases.values() for c in stratum])}
    result.update({task: {**describe(stratum), "by_seed": stratum} for task, stratum in cases.items()})
    if args.confirmation:
        row, = rows_at(args.confirmation)
        result["confirmation"] = confirm(row, rows[row["task"], row["seed"]])
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
