#!/usr/bin/env python3
"""Research 3C-2: Empirical left-right (Z_2) asymmetry test on 133 real 100L games (24,909 locks).
Compares mirrored column pairs (c, 9-c) for c in 0..4:
  - Total placed mino cells per column
  - Holes dug per column (null baseline)
  - Post-dig immediate seal count per hole column
  - V_fit / V_seal1 counts by hole column (using phase2/data/vfit_anatomy.csv)
  - I-piece vertical orientation (rot 1 vs rot 3) and column distribution
"""
import csv
import json
import math
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
from extract import DATA, NEON_159, SEEDS_FILE, hole_of_row, normalize_trace
from lemma_check import deadline_mask, piece_cells_from_placement

OUT_JSON = BASE / "phase3" / "data" / "lr_symmetry.json"
VFIT_CSV = BASE / "phase2" / "data" / "vfit_anatomy.csv"


def z_binom(left, right):
    n = left + right
    if n == 0:
        return 0.0
    return (left - right) / math.sqrt(n)


def main():
    seeds = [s.strip() for s in SEEDS_FILE.read_text().splitlines() if s.strip()]
    placed_col = [0] * 10
    dig_hole_col = [0] * 10
    dig_seal_col = [0] * 10
    i_vert_rot = {"rot1": 0, "rot3": 0}
    i_vert_col = [0] * 10
    s_locks_col = [0] * 10
    z_locks_col = [0] * 10
    j_locks_col = [0] * 10
    l_locks_col = [0] * 10
    total_locks = 0

    all_paths = []
    for strat in ("flux", "kite", "bc4"):
        for seed in seeds:
            p = DATA / "traces" / strat / f"{seed}.jsonl.gz"
            if p.exists():
                all_paths.append((strat, seed, p))
    if NEON_159.exists():
        all_paths.append(("neon159", "neon159", NEON_159))

    for strat, seed, p in all_paths:
        _, turns, _ = normalize_trace(p)
        for idx, t in enumerate(turns):
            total_locks += 1
            g = t["g"]
            rows = t["rows"]
            dl = deadline_mask(t["deadline"])
            board = list(rows) + [dl]
            h = hole_of_row(rows[g - 1])
            cells = piece_cells_from_placement(t["placement"])
            pc, _, _, rot = t["placement"]

            for r, c in cells:
                placed_col[c] += 1
            if pc == "S":
                s_locks_col[h] += 1
            elif pc == "Z":
                z_locks_col[h] += 1
            elif pc == "J":
                j_locks_col[h] += 1
            elif pc == "L":
                l_locks_col[h] += 1
            elif pc == "I" and rot in (1, 3):
                # Verify vertical (all 4 cells share same column)
                cs = {c for _, c in cells}
                assert len(cs) == 1
                vc = next(iter(cs))
                i_vert_col[vc] += 1
                i_vert_rot["rot1" if rot == 1 else "rot3"] += 1

            tmp = list(board)
            for r, c in cells:
                if 0 <= r < 20:
                    tmp[r] |= 1 << c
                elif r == 20:
                    tmp[20] |= 1 << c
            dug = any(r < g and tmp[r] == 0x3FF for r in range(g))
            if dug and idx + 1 < len(turns):
                dig_hole_col[h] += 1
                nxt = turns[idx + 1]
                gn = nxt["g"]
                hn = hole_of_row(nxt["rows"][gn - 1])
                l1n = nxt["rows"][gn] if gn < 20 else deadline_mask(nxt["deadline"])
                if (l1n >> hn) & 1:
                    dig_seal_col[h] += 1

    # Load V_fit / V_seal1 / V_clean by hole column from phase2 CSV
    vfit_h = [0] * 10
    vseal1_h = [0] * 10
    vclean_h = [0] * 10
    with VFIT_CSV.open() as f:
        for r in csv.DictReader(f):
            hc = int(r["h"])
            vfit_h[hc] += 1
            if r["subclass"] == "V_seal1":
                vseal1_h[hc] += 1
            elif r["subclass"] == "V_clean":
                vclean_h[hc] += 1

    def pair_report(arr):
        left = sum(arr[:5])
        right = sum(arr[5:])
        pairs = [
            {
                "cols": f"{c} vs {9-c}",
                "left": arr[c],
                "right": arr[9 - c],
                "diff": arr[c] - arr[9 - c],
                "z": round(z_binom(arr[c], arr[9 - c]), 2),
            }
            for c in range(5)
        ]
        return {
            "left_0_4": left,
            "right_5_9": right,
            "diff_L_minus_R": left - right,
            "z_overall": round(z_binom(left, right), 2),
            "per_col": arr,
            "pairs": pairs,
        }

    out = {
        "games": len(all_paths),
        "total_locks": total_locks,
        "placed_cells": pair_report(placed_col),
        "dig_holes_null": pair_report(dig_hole_col),
        "post_dig_seals_by_prev_hole": pair_report(dig_seal_col),
        "vfit_by_hole": pair_report(vfit_h),
        "vseal1_by_hole": pair_report(vseal1_h),
        "vclean_by_hole": pair_report(vclean_h),
        "i_vertical_by_col": pair_report(i_vert_col),
        "i_vertical_rot1_vs_rot3": {
            "rot1": i_vert_rot["rot1"],
            "rot3": i_vert_rot["rot3"],
            "z": round(z_binom(i_vert_rot["rot1"], i_vert_rot["rot3"]), 2),
        },
        "S_vs_Z_total": {
            "S": sum(s_locks_col),
            "Z": sum(z_locks_col),
            "z": round(z_binom(sum(s_locks_col), sum(z_locks_col)), 2),
        },
        "J_vs_L_total": {
            "J": sum(j_locks_col),
            "L": sum(l_locks_col),
            "z": round(z_binom(sum(j_locks_col), sum(l_locks_col)), 2),
        },
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
