#!/usr/bin/env python3
"""Re-verify Flux 159-piece finish, Tilt seed 7458803121814958063, and a paired
sample of 20 blind seeds (60 games across flux/kite/tilt) on the fixed simulator
and fixed FinesseFinder + srs-shape-table.json.
"""
from __future__ import annotations

import csv
import gzip
import json
import os
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
RELEASE = Path(os.environ.get("CARGO_TARGET_DIR", REPO / "target")).resolve() / "release"
HUNT = RELEASE / "digkiwi-hunt"
BOUNDED = RELEASE / "examples/bounded"


def reverify_flux_159() -> dict:
    with gzip.open(REPO / "research/flux/evidence/15818451016100473251.jsonl.gz", "rt") as f:
        arch = [json.loads(l) for l in f]
    raw = subprocess.check_output(
        [str(HUNT), "15818451016100473251", "uniform", "161", "on", "margin"],
        cwd=REPO,
        stderr=subprocess.DEVNULL,
    ).splitlines()
    fixed = [json.loads(l) for l in raw]

    selected_diffs = 0
    board_diffs = 0
    path_diffs = 0
    orig_keystrokes = 0
    fixed_keystrokes = 0
    for a, b in zip(arch[1:-1], fixed[1:-1]):
        if a["selected"] != b["selected"]:
            selected_diffs += 1
        if a["rows"] != b["rows"]:
            board_diffs += 1
        if a["path"] != b["path"]:
            path_diffs += 1
        orig_keystrokes += 1 + (0 if a["path"] == "[]" else len(a["path"][1:-1].split(", ")))
        fixed_keystrokes += 1 + (0 if b["path"] == "[]" else len(b["path"][1:-1].split(", ")))

    return {
        "end": fixed[-1],
        "same_turns": len(arch) == len(fixed),
        "selected_diffs": selected_diffs,
        "board_diffs": board_diffs,
        "path_diffs_due_to_finesse_fix": path_diffs,
        "orig_total_keystrokes": orig_keystrokes,
        "fixed_total_keystrokes": fixed_keystrokes,
    }


def reverify_tilt_7458803121814958063() -> dict:
    raw = subprocess.check_output(
        [str(BOUNDED), "7458803121814958063", "tilt"],
        cwd=REPO,
        stderr=subprocess.DEVNULL,
    ).splitlines()
    recs = [json.loads(l) for l in raw]
    t103 = recs[103]
    t104 = recs[104] if len(recs) > 105 else None
    return {
        "end": recs[-1],
        "turn_103_selected": t103["selected"],
        "turn_103_path": t103["path"],
        "turn_104_deadline": "".join(t104["deadline"]) if t104 and "deadline" in t104 else None,
        "turn_104_cleared": (100 - t104["remaining"]) if t104 and "remaining" in t104 else None,
    }


def reverify_paired_blind_sample(n_seeds: int = 20) -> dict:
    by_seed_arm = {}
    seeds_order = []
    with (REPO / "research/bounded/results/games.csv").open() as f:
        for r in csv.DictReader(f):
            key = (r["seed"], r["arm"])
            by_seed_arm[key] = r
            if r["seed"] not in seeds_order:
                seeds_order.append(r["seed"])

    sample_seeds = seeds_order[:n_seeds]
    summary = {"seeds_checked": n_seeds, "games_checked": 0, "exact_outcome_matches": 0, "diffs": []}
    for seed in sample_seeds:
        for arm in ("flux", "kite", "tilt"):
            ref = by_seed_arm[(seed, arm)]
            raw = subprocess.check_output(
                [str(BOUNDED), seed, arm], cwd=REPO, stderr=subprocess.DEVNULL
            ).splitlines()
            end = json.loads(raw[-1])
            summary["games_checked"] += 1
            if (
                end["status"] == ref["status"]
                and end["pieces"] == int(ref["pieces"])
                and end["cleared"] == int(ref["cleared"])
            ):
                summary["exact_outcome_matches"] += 1
            else:
                summary["diffs"].append(
                    {
                        "seed": seed,
                        "arm": arm,
                        "ref": {
                            "status": ref["status"],
                            "pieces": int(ref["pieces"]),
                            "cleared": int(ref["cleared"]),
                        },
                        "fixed": end,
                    }
                )
    return summary


def main() -> None:
    report = {
        "flux_159_reverify": reverify_flux_159(),
        "tilt_7458803121814958063_reverify": reverify_tilt_7458803121814958063(),
        "paired_blind_20_seeds_60_games": reverify_paired_blind_sample(20),
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
