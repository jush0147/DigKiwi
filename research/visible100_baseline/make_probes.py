#!/usr/bin/env python3
"""Select fixed observations from historical full 100L BC-4 traces."""

import gzip
import json
from pathlib import Path

from run import HERE


def observations():
    data = HERE.parent / "full_cheese_9l" / "data"
    for name in ("native100_reference", "transfer100_control"):
        with gzip.open(data / f"{name}.jsonl.gz", "rt") as source:
            for line in source:
                game = json.loads(line)
                remaining = 100
                for i, turn in enumerate(game["turns"], 1):
                    obs = turn["before"]
                    if not obs["deadline"].strip():
                        yield {
                            "id": f"{game['seed']}-{i}",
                            "before": obs,
                            "remaining": remaining,
                        }
                    remaining -= turn["dug"]


def main():
    states = list(observations())
    probes = []
    for visible in range(3, 10):
        matching = [p for p in states if p["before"]["garbage"] == visible and p["remaining"] > visible]
        first = matching[0]
        probes.append(first)
        seed = first["id"].split("-")[0]
        developed = next(
            p for p in matching
            if not p["id"].startswith(seed + "-") and len(p["before"]["board_bottom_up"]) > visible
        )
        probes.append(developed)
    actual_end = next(p for p in states if p["remaining"] == p["before"]["garbage"])
    probes.append({**actual_end, "id": f"endgame-{actual_end['id']}"})
    for g in (3, 6, 9):
        partial = [p for p in probes if p["before"]["garbage"] == g and p["remaining"] > g]
        first = next((p for p in partial if p["remaining"] < 100), partial[0])
        alternate = 100 if first["remaining"] < 100 else 77
        probes.append({**first, "id": f"invariance-{first['id']}", "remaining": alternate})
    print(json.dumps(probes, indent=2))


if __name__ == "__main__":
    main()
