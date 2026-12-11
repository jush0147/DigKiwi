#!/usr/bin/env python3
"""Build post-commit probe observations and compare their placements with recorded locks."""

import argparse
from pathlib import Path
import json

from analyze import read_lines
from run import ARMS


def cases(game):
    remaining = 100
    for lock, turn in enumerate(game["turns"], 1):
        after = turn["after_empty_hold"]
        if after:
            assert turn["inputs"][0] == "Hold"
            yield {
                "id": f'{game["seed"]}-{game["scope"]}-{lock}',
                "before": after,
                "remaining": remaining,
                "hold_committed": True,
                "expected_inputs": turn["inputs"][1:],
                "genuine_new_preview": turn["before"]["bag_mask"].bit_count() > 1,
            }
        remaining -= turn["dug"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("primary", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    games = read_lines(args.primary)
    if not args.verify:
        args.output.mkdir(parents=True, exist_ok=True)
    summary = {}
    for arm in ARMS:
        entries = [p for g in games if g["scope"] == arm for p in cases(g)]
        if args.verify:
            trace = read_lines(args.output / f"{arm}.jsonl")
            assert {p["id"] for p in entries} == {p["id"] for p in trace}
            assert all(not q["search"]["branches"]["root_hold_available"] for q in trace)
            result = {q["id"]: q for q in trace}
            summary[arm] = {
                "count": len(entries),
                "genuine_new_preview": sum(p["genuine_new_preview"] for p in entries),
                "changed": [p["id"] for p in entries if result[p["id"]]["inputs"] != p["expected_inputs"]],
                "total_cpu_seconds": sum(phase["cpu_ns"] for q in trace
                                         for phase in q["search"]["phases"]) / 1e9,
            }
        else:
            (args.output / f"{arm}.json").write_text(json.dumps(entries, indent=2) + "\n")
    if args.verify:
        print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
