#!/usr/bin/env python3
"""Compare the original shortlist with two probed lower-ranked roots."""

import argparse
import json
from pathlib import Path
from statistics import mean

from fit import rows_at
from run import PLAN


def deltas(labels, base):
    return [mean(x - y for x, y in zip(label["costs"], base)) for label in labels]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("near", type=Path)
    parser.add_argument("outside", type=Path)
    args = parser.parse_args()
    near = {(x["task"], x["seed"]): x for x in rows_at(args.near)}
    outside = {(x["task"], x["seed"]): x for x in rows_at(args.outside)}
    out = {}
    for task, seeds in PLAN["modes"]["outside"].items():
        details = []
        for seed in seeds:
            a = near[task, seed]
            b = outside[task, seed]
            assert a["observation"] == b["observation"]
            if not b["labels"]:
                details.append({"seed": seed, "outside_ranks": []})
                continue
            base = a["labels"][0]
            same_base = b["labels"][0]
            assert base["inputs"] == same_base["inputs"] and base["costs"] == same_base["costs"]
            assert [r["suffix_seed"] for r in base["rollouts"]] == [
                r["suffix_seed"] for r in same_base["rollouts"]
            ]
            first = deltas(a["labels"][1:], base["costs"])
            later = deltas(b["labels"][1:], base["costs"])
            details.append({
                "seed": seed,
                "outside_ranks": [int(label["features"][0]) + 1 for label in b["labels"][1:]],
                "near_deltas": first, "outside_deltas": later,
                "near_hindsight": min(0, *first),
                "expanded_hindsight": min(0, *first, *later),
            })
        comparable = [r for r in details if r["outside_ranks"]]
        out[task] = {
            "sources": len(details), "comparable": len(comparable),
            "near_hindsight_mean": mean(r["near_hindsight"] for r in comparable) if comparable else None,
            "expanded_hindsight_mean": mean(r["expanded_hindsight"] for r in comparable) if comparable else None,
            "outside_improved": sum(r["expanded_hindsight"] < r["near_hindsight"] for r in comparable),
            "by_seed": details,
        }
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
