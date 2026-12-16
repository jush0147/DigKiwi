#!/usr/bin/env python3
"""Statistical, provenance, and evidence-chain audit of research/flux/evidence/."""
from __future__ import annotations

import csv
import gzip
import hashlib
import json
import math
import statistics
import zipfile
from collections import Counter
from pathlib import Path

REPO = Path("/home/antigravity/jush0147/DigKiwi")
EVIDENCE = REPO / "research/flux/evidence"


def main() -> None:
    out: dict = {}

    # 1. Verify standalone files match copies inside study.zip byte-for-byte
    with zipfile.ZipFile(EVIDENCE / "study.zip") as zf:
        copies_match = {}
        for name in ("draw.json", "0906.json", "15818451016100473251.jsonl.gz"):
            copies_match[name] = (EVIDENCE / name).read_bytes() == zf.read(name)
        out["standalone_copies_match_zip"] = copies_match

        # 2. Analyze batch-level statistics across all 1024 batches
        gate_by_batch = [[] for _ in range(14)]
        cpu_by_batch = []
        wall_by_batch = []
        survivors = []
        for b in range(1024):
            rep = json.loads(zf.read(f"{b:04}.json"))
            cpu_by_batch.append(rep["cpu_s"])
            wall_by_batch.append(rep["wall_s"])
            bc = [0] * 14
            for p in rep["panels"]:
                for i, c in enumerate(p["counts"]):
                    bc[i] += c
            for i in range(14):
                gate_by_batch[i].append(bc[i])
            survivors.extend(rep["games"])

        # Compare batch 906 against the distribution of all 1024 batches
        batch_906_gate0 = gate_by_batch[0][906]
        mean_g0 = statistics.mean(gate_by_batch[0])
        std_g0 = statistics.stdev(gate_by_batch[0])
        out["batch_stats"] = {
            "total_batches": 1024,
            "total_cpu_s": round(sum(cpu_by_batch), 2),
            "total_wall_s": round(sum(wall_by_batch), 2),
            "gate0_mean_per_batch": round(mean_g0, 2),
            "gate0_std_per_batch": round(std_g0, 2),
            "gate0_expected_binomial_std": round(
                math.sqrt(32768 * (mean_g0 / 32768) * (1 - mean_g0 / 32768)), 2
            ),
            "batch_906_gate0": batch_906_gate0,
            "batch_906_zscore_gate0": round((batch_906_gate0 - mean_g0) / std_g0, 3),
        }

        # Top 10 survivors by cleared lines and fewest pieces
        top_survivors = sorted(survivors, key=lambda g: (-g["cleared"], g["pieces"]))[:10]
        out["top_10_survivors"] = [
            {
                "seed": g["seed"],
                "status": g["status"],
                "cleared": g["cleared"],
                "pieces": g["pieces"],
            }
            for g in top_survivors
        ]

        # 3. Check blind.json vs typical.csv
        blind = json.loads(zf.read("blind.json"))
        blind_seeds = [g["seed"] for g in blind["games"]]
        with (EVIDENCE / "typical.csv").open() as f:
            typ_rows = list(csv.DictReader(f))
        assert [r["seed"] for r in typ_rows] == blind_seeds, "typical.csv seed order mismatch"
        typ_pieces = [int(r["pieces"]) for r in typ_rows]
        out["typical_64_blind"] = {
            "count": len(typ_pieces),
            "all_finish_100": all(r["status"] == "finish" and int(r["cleared"]) == 100 for r in typ_rows),
            "min_pieces": min(typ_pieces),
            "median_pieces": statistics.median(typ_pieces),
            "mean_pieces": round(statistics.mean(typ_pieces), 4),
            "stdev_pieces": round(statistics.stdev(typ_pieces), 4),
            "max_pieces": max(typ_pieces),
            "zscore_of_159_vs_typical": round(
                (159 - statistics.mean(typ_pieces)) / statistics.stdev(typ_pieces), 3
            ),
        }

        # 4. Check 159.tsv matches 15818451016100473251.jsonl.gz
        tsv_lines = (EVIDENCE / "159.tsv").read_text().splitlines()
        assert len(tsv_lines) == 160  # header + 159 turns
        trace_lines = [
            json.loads(l)
            for l in gzip.decompress(zf.read("15818451016100473251.jsonl.gz")).splitlines()
        ]
        turns = trace_lines[1:-1]
        tsv_matches = True
        for i, (tline, rec) in enumerate(zip(tsv_lines[1:], turns)):
            cols = tline.split("\t")
            expected_path = (
                rec["path"][1:-1].replace(", ", " ") + (" HD" if rec["path"] != "[]" else "HD")
            ).strip()
            expected_hold = rec["hold"] if rec["hold"] is not None else "-"
            expected_next5 = "".join(rec["q"])
            sel = rec["selected"]
            cleared_before = 100 - rec["remaining"]
            cleared_after = (
                100 - turns[i + 1]["remaining"] if i + 1 < len(turns) else 100
            )
            expected_cols = [
                str(i),
                str(cleared_before),
                str(rec["g"]),
                expected_hold,
                rec["cur"],
                expected_next5,
                sel[0],
                str(sel[1]),
                str(sel[2]),
                str(sel[3]),
                expected_path,
                str(cleared_after),
            ]
            if cols != expected_cols:
                tsv_matches = False
                break
        out["tsv_159_matches_trace"] = tsv_matches

        # 5. Check winning trace details: how many turns used Flux vs fallback to BC-4?
        flux_turns = sum(
            1 for rec in turns if any(s[0] == "flux" for s in rec["profile"]["stages"])
        )
        total_nodes = sum(rec["nodes"] for rec in turns)
        # Check when endgame win was first found (stage1 <= -500000)
        first_goal_turn = next(
            (rec["turn"] for rec in turns if rec["selected"][5] <= -500_000), None
        )
        # Check if any turn had selected rank != 0 (i.e. FinesseFinder failed on Flux's #1 choice)
        fallback_ranks = [
            (rec["turn"], rec["panel"][1]) for rec in turns if rec["panel"][1] != 0
        ]
        out["winning_trace_internals"] = {
            "total_turns": len(turns),
            "flux_stage_turns": flux_turns,
            "total_nodes": total_nodes,
            "first_goal_turn": first_goal_turn,
            "nonzero_selected_rank_turns": fallback_ranks,
        }

    print(json.dumps(out, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
