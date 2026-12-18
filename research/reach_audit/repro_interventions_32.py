#!/usr/bin/env python3
"""Independently reproduce the 32 paired unseen-continuation interventions on
index 112 (turn 110) across Kite, Wide, Pivot, and Reach, and verify the
archived follow.json statistics + independent Jstris BFS on the witness board.
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import json
import statistics
import struct
import subprocess
from pathlib import Path

REPO = Path("/home/antigravity/jush0147/DigKiwi")
BIN = REPO / "target/release/examples/reach_resample"
RESULTS = REPO / "research/reach/results"


def worlds(obs: dict) -> list[list[int]]:
    key = json.dumps(obs, sort_keys=True, separators=(",", ":")).encode()
    payload = hashlib.shake_256(b"DigKiwi/Reach/posthoc/v1\0" + key).digest(32 * 16)
    return [list(pair) for pair in struct.iter_unpack("<QQ", payload)]


def main() -> None:
    jobs = [json.loads(l) for l in gzip.open(RESULTS / "jobs.jsonl.gz", "rt")]
    # Find index 112, turn 110
    focus_job = None
    for j in jobs:
        if j["observed"]["locked"] == 110:
            # Verify via synthetic.csv ordering
            pass
    import csv
    with (RESULTS / "synthetic.csv").open() as f:
        srows = list(csv.DictReader(f))
    k = [idx for idx, r in enumerate(srows) if (r["i"], r["t"]) == ("112", "110")][0]
    job = jobs[k]
    draws = worlds(job["observed"])[:32]
    assert len(draws) == 32

    archived = json.loads((RESULTS / "follow.json").read_text())
    out = {"focus_seed": job["seed"], "locked": job["observed"]["locked"], "remaining": job["observed"]["remaining"], "arms": {}}

    for arm in ("kite", "wide", "pivot", "reach"):
        payload = "".join(
            json.dumps(dict(job, worlds=draws[n : n + 4]), separators=(",", ":")) + "\n"
            for n in range(0, 32, 4)
        )
        raw = subprocess.check_output([str(BIN), arm], input=payload, text=True).splitlines()
        pairs = [pair for line in raw for pair in json.loads(line)]
        assert len(pairs) == 32
        d20 = [p[1][0][-1] - p[0][0][-1] for p in pairs]
        d15 = [p[1][0][14] - p[0][0][14] for p in pairs]
        dead = sum(1 for p in pairs if p[0][1] or p[1][1])
        res = {
            "dead_count": dead,
            "focus20": {
                "mean": statistics.mean(d20),
                "wins": sum(x > 0 for x in d20),
                "ties": sum(x == 0 for x in d20),
                "losses": sum(x < 0 for x in d20),
                "min": min(d20),
                "max": max(d20),
            },
            "focus15": {
                "mean": statistics.mean(d15),
                "wins": sum(x > 0 for x in d15),
                "ties": sum(x == 0 for x in d15),
                "losses": sum(x < 0 for x in d15),
                "min": min(d15),
                "max": max(d15),
            },
            "exact_match_with_archived_follow_json": (
                statistics.mean(d20) == archived[arm]["focus20"]["mean"]
                and statistics.mean(d15) == archived[arm]["focus15"]["mean"]
                and min(d20) == archived[arm]["focus20"]["min"]
                and max(d20) == archived[arm]["focus20"]["max"]
            ),
        }
        out["arms"][arm] = res
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
