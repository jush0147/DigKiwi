#!/usr/bin/env python3
"""Enumerate tetromino dig residuals, bottom-row widths, and column parity deltas
directly from support/guideline.json, matching block-stacker's rotate_coord."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GUIDELINE = ROOT / "support" / "guideline.json"
OUT = Path(__file__).resolve().parent / "data" / "shapes.json"

PIECES = ["I", "O", "T", "S", "Z", "J", "L"]


def rotate_coord(coord, w, r):
    x, y = coord  # (row, col), row increases upward
    for _ in range(r % 4):
        x, y = w - y - 1, x
    return (x, y)


def normalize_cells(cells):
    r0 = min(r for r, _ in cells)
    c0 = min(c for _, c in cells)
    return tuple(sorted((r - r0, c - c0) for r, c in cells))


def main():
    spec = json.loads(GUIDELINE.read_text())["minos"]
    catalog = {}
    for p in PIECES:
        w = spec[p]["width"]
        base = spec[p]["coords"]
        seen = set()
        orientations = []
        dig_entries = []
        bottom_widths = set()
        parity_deltas = set()

        for rot in range(4):
            raw = [rotate_coord(c, w, rot) for c in base]
            cells = normalize_cells(raw)
            if cells in seen:
                continue
            seen.add(cells)

            # Bottom row (r == 0)
            row0 = sorted(c for r, c in cells if r == 0)
            # Check if row0 is contiguous (for non-dig flat placement)
            is_contig0 = (row0[-1] - row0[0] + 1 == len(row0))
            assert is_contig0, f"Unexpected non-contiguous row0 for {p} rot {rot}: {row0}"
            bottom_widths.add(len(row0))

            # Column parity: s(c) = +1 if c even else -1
            # For every absolute horizontal shift c0, delta = sum s(c+c0) = (-1)^c0 * sum s(c)
            p_raw = sum(1 if c % 2 == 0 else -1 for _, c in cells)
            parity_deltas.add(abs(p_raw))

            orientations.append({
                "rot": rot,
                "cells": [[r, c] for r, c in cells],
                "row0_width": len(row0),
                "abs_col_parity": abs(p_raw),
            })

            # Dig residual characterization:
            # A placement digs the top garbage hole (0, h) iff exactly one cell is at r==0,
            # say (0, c_d), AND its unique orthogonal neighbor in the piece is directly above (1, c_d).
            if len(row0) == 1:
                c_d = row0[0]
                cell_set = set(cells)
                assert (1, c_d) in cell_set, f"Cell (0,{c_d}) has no cell above in {p} rot {rot}"
                # Check all neighbors of (0, c_d)
                nbrs = [n for n in [(0, c_d - 1), (0, c_d + 1), (-1, c_d), (1, c_d)] if n in cell_set]
                assert nbrs == [(1, c_d)]
                # Layer 1 relative to h = c_d
                layer1 = sorted(c - c_d for r, c in cells if r == 1)
                # Verify layer1 is contiguous and contains 0
                assert 0 in layer1 and layer1[-1] - layer1[0] + 1 == len(layer1)
                above = [(r - 1, c - c_d) for r, c in cells if r >= 2]
                z_add = len(above)
                assert len(layer1) + z_add == 3
                dig_entries.append({
                    "rot": rot,
                    "l1_min": layer1[0],
                    "l1_max": layer1[-1],
                    "l1_offsets": layer1,
                    "l1_len": len(layer1),
                    "z_add": z_add,
                    "cells_rel": [[r, c - c_d] for r, c in cells],
                    "above_rel": [[r, c] for r, c in above],
                })

        # Deduplicate dig entries by (l1_min, l1_max) for W1 (keep full list too)
        w1_dig = sorted({(e["l1_min"], e["l1_max"]) for e in dig_entries})
        catalog[p] = {
            "distinct_orientations": len(orientations),
            "bottom_widths": sorted(bottom_widths),
            "abs_col_parity_values": sorted(parity_deltas),
            "orientations": orientations,
            "dig_entries": dig_entries,
            "w1_dig_segments": [[a, b] for a, b in w1_dig],
        }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(catalog, indent=2) + "\n")

    print("=== Tetromino Catalog (from support/guideline.json) ===")
    for p in PIECES:
        c = catalog[p]
        segs = [(a, b) for a, b in c["w1_dig_segments"]]
        print(
            f"{p}: orients={c['distinct_orientations']}  W_t={c['bottom_widths']}  "
            f"|parity|={c['abs_col_parity_values']}  dig_segs={segs}  "
            f"(z_add={[3 - (b - a + 1) for a, b in segs]})"
        )


if __name__ == "__main__":
    main()
