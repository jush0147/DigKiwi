#!/usr/bin/env python3
"""Counterfactual ruleset test: fix the upstream I-piece CW 1->2 kick #5 typo
([-1, -2] -> [-1, 2]) in support/guideline.json in a temporary build and test
whether Flux still reproduces the exact 159-piece finish on seed 15818451016100473251.
"""
from __future__ import annotations

import gzip
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

REPO = Path("/home/antigravity/jush0147/DigKiwi")
TRACE = REPO / "research/flux/evidence/15818451016100473251.jsonl.gz"


def main() -> None:
    with gzip.open(TRACE, "rt") as f:
        arch = [json.loads(l) for l in f]

    with tempfile.TemporaryDirectory(prefix="flux-fix-ikick-") as work:
        tree = Path(work)
        for folder in ("support", "blockfish-engine", "block-stacker", "blockfish-client", "models"):
            shutil.copytree(REPO / folder, tree / folder, ignore=shutil.ignore_patterns("target"))
        for file in ("Cargo.toml", "Cargo.lock"):
            shutil.copy(REPO / file, tree / file)

        gpath = tree / "support/guideline.json"
        text = gpath.read_text()
        old = '">2": [[0, 0], [0, -1], [0, 2], [2, -1], [-1, -2]],'
        new = '">2": [[0, 0], [0, -1], [0, 2], [2, -1], [-1, 2]],'
        assert text.count(old) == 1
        gpath.write_text(text.replace(old, new, 1))

        subprocess.run(
            [
                "cargo",
                "build",
                "--locked",
                "--release",
                "-p",
                "blockfish",
                "--features",
                "flux",
                "--bin",
                "digkiwi-hunt",
            ],
            cwd=tree,
            env={**os.environ, "CARGO_TARGET_DIR": str(tree / "target")},
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        raw = subprocess.check_output(
            [
                str(tree / "target/release/digkiwi-hunt"),
                "15818451016100473251",
                "uniform",
                "161",
                "on",
                "margin",
            ],
            cwd=tree,
            stderr=subprocess.DEVNULL,
        ).splitlines()
        fixed = [json.loads(l) for l in raw]

    first_diff_turn = None
    for i, (a, b) in enumerate(zip(arch[1:-1], fixed[1:-1])):
        if a["path"] != b["path"] or a["selected"] != b["selected"]:
            first_diff_turn = {
                "turn": i,
                "orig_path": a["path"],
                "fixed_path": b["path"],
                "orig_selected": a["selected"],
                "fixed_selected": b["selected"],
            }
            break
    node_diffs = [
        (a["turn"], a["nodes"], b["nodes"])
        for a, b in zip(arch[1:-1], fixed[1:-1])
        if a["nodes"] != b["nodes"]
    ]
    print(
        json.dumps(
            {
                "fixed_end": fixed[-1],
                "same_length": len(arch) == len(fixed),
                "first_action_diff": first_diff_turn,
                "node_diff_turns_count": len(node_diffs),
                "first_5_node_diffs": node_diffs[:5],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
