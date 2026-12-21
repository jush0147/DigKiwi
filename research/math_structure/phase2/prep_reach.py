#!/usr/bin/env python3
"""Stream normalized per-lock JSONL from all 133 gzipped traces to lab/target/release/reach_audit."""
import json
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
from extract import DATA, NEON_159, SEEDS_FILE, hole_of_row, normalize_trace
from lemma_check import deadline_mask, piece_cells_from_placement
from taxonomy import dig_fits_geometrically

BIN = BASE / "lab" / "target" / "release" / "reach_audit"
OUT_JSON = BASE / "phase2" / "data" / "vfit_anatomy.json"
OUT_CSV = BASE / "phase2" / "data" / "vfit_anatomy.csv"


def emit_game(proc, strat, seed, turns):
    for t in turns:
        g = t["g"]
        rows = t["rows"]
        dl = deadline_mask(t["deadline"])
        board = list(rows) + [dl]
        h = hole_of_row(rows[g - 1])
        h_next = hole_of_row(rows[g - 2]) if g >= 2 else -1
        h_next2 = hole_of_row(rows[g - 3]) if g >= 3 else -1
        l1 = board[g]
        cells = piece_cells_from_placement(t["placement"])
        tmp = list(board)
        for r, c in cells:
            if 0 <= r < 20:
                tmp[r] |= 1 << c
            elif r == 20:
                tmp[20] |= 1 << c
        dug = any(r < g and tmp[r] == 0x3FF for r in range(g))
        alt = t["hold"] if t["hold"] is not None else t["next"][0]
        is_vfit = False
        if (
            not dug
            and t["piece"] != "O"
            and ((l1 >> h) & 1) == 0
            and not any((board[r] >> h) & 1 for r in range(g + 1, 21))
        ):
            avail = [t["cur"], alt]
            is_vfit = any(dig_fits_geometrically(ap, board, g, h) for ap in avail)

        rec = {
            "strategy": strat,
            "seed": seed,
            "turn": t["turn"],
            "g": g,
            "h": h,
            "h_next": h_next,
            "h_next2": h_next2,
            "dl": dl,
            "cur": t["cur"],
            "alt": alt,
            "piece": t["piece"],
            "used_hold": t["used_hold"],
            "rows": rows,
            "actual_cells": [[r, c] for r, c in cells],
            "is_vfit": is_vfit,
        }
        proc.stdin.write(json.dumps(rec) + "\n")


def main():
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.Popen(
        [str(BIN), "--out-json", str(OUT_JSON), "--out-csv", str(OUT_CSV)],
        stdin=subprocess.PIPE,
        text=True,
    )
    seeds = [s.strip() for s in SEEDS_FILE.read_text().splitlines() if s.strip()]
    for strat in ("flux", "kite", "bc4"):
        for seed in seeds:
            p = DATA / "traces" / strat / f"{seed}.jsonl.gz"
            if not p.exists():
                continue
            _, turns, _ = normalize_trace(p)
            emit_game(proc, strat, seed, turns)
    if NEON_159.exists():
        meta, turns, _ = normalize_trace(NEON_159)
        emit_game(proc, "neon159", str(meta["seed"]), turns)

    proc.stdin.close()
    rc = proc.wait()
    if rc != 0:
        sys.exit(rc)
    print(OUT_JSON.read_text())


if __name__ == "__main__":
    main()
