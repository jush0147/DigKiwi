#!/usr/bin/env python3
"""Independent adversarial verifier for DigKiwi Flux 159-piece result.

Does NOT import research/flux/verify.py or research/flux/run.py.
Cross-checks:
1. support/guideline.json vs jstris-replay-reconstructor/jstris_replay/simulator.py
   (shapes, spawn positions, 90-deg SRS kicks, 180-deg Jstris kicks).
2. Full 159-turn replay of seed 15818451016100473251 using jstris-replay-reconstructor's
   exact Jstris physics (PIECE_DEFS, JLSTZ_KICKS, I_KICKS, O_KICKS, spawn, deadline).
3. Strict Next-5 visibility, 7-bag legality, Hold legality, garbage refill rules,
   and kick usage audit (specifically checking whether any discrepant kick is used).
4. Independent SHAKE256 stream reconstruction & study.zip statistical/integrity audit.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import struct
import sys
import zipfile
from collections import Counter
from pathlib import Path

# Import Jstris reference definitions from jstris-replay-reconstructor
sys.path.insert(0, "/home/antigravity/jush0147/jstris-replay-reconstructor")
from jstris_replay.simulator import (  # noqa: E402
    I_KICKS,
    JLSTZ_KICKS,
    O_KICKS,
    PIECE_DEFS,
)

REPO = Path("/home/antigravity/jush0147/DigKiwi")
GUIDELINE = json.loads((REPO / "support/guideline.json").read_text())
EVIDENCE_DIR = REPO / "research/flux/evidence"
NAME_TO_JSTRIS_ID = {d["name"]: pid for pid, d in PIECE_DEFS.items()}
COLORS_ORDER = "IOTSZJL"  # blockfish color_to_idx order


def audit_ruleset_vs_jstris() -> dict:
    """Compare DigKiwi's guideline.json + JSTRIS_180_KICKS against Jstris simulator.py."""
    discrepancies = []

    # Check shapes & spawn coordinates
    for name, pid in NAME_TO_JSTRIS_ID.items():
        pdef = PIECE_DEFS[pid]
        gmino = GUIDELINE["minos"][name]
        w = gmino["width"]
        # Convert Jstris (x, y) where y=0 is top row (DigKiwi y=19) to DigKiwi (i, j) where i=0 is bottom
        sx_j, sy_j = pdef["spawn"]
        si_g, sj_g = gmino["spawn"]
        for rot in range(4):
            # Jstris occupied cells at spawn (in DigKiwi coords: i = 19 - (sy_j + r), j = sx_j + c)
            j_cells = set()
            mat = pdef["blocks"][rot]
            for r in range(len(mat)):
                for c in range(len(mat[r])):
                    if mat[r][c]:
                        j_cells.add((19 - (sy_j + r), sx_j + c))

            # DigKiwi occupied cells at spawn
            coords = [tuple(x) for x in gmino["coords"]]
            for _ in range(rot):
                coords = [(w - 1 - col, row) for row, col in coords]
            g_cells = {(si_g + row, sj_g + col) for row, col in coords}

            if j_cells != g_cells:
                discrepancies.append(
                    {
                        "kind": "shape_or_spawn_mismatch",
                        "piece": name,
                        "rot": rot,
                        "jstris": sorted(j_cells),
                        "digkiwi": sorted(g_cells),
                    }
                )

        # Check 90-degree kicks
        jkicks = pdef["kicks"]
        gkicks = gmino["kicks"]
        for r0 in range(4):
            for dr, prefix in [(1, ">"), (-1, "<")]:
                r1 = (r0 + dr) % 4
                j_list = [(ky, kx) for (kx, ky) in jkicks[r0][dr]]
                key = f"{prefix}{r1}"
                g_list = [tuple(k) for k in gkicks.get(key, [[0, 0]])]
                if j_list != g_list:
                    discrepancies.append(
                        {
                            "kind": "kick_90_mismatch",
                            "piece": name,
                            "from_rot": r0,
                            "to_rot": r1,
                            "dir": "CW" if dr == 1 else "CCW",
                            "jstris_dy_dx": j_list,
                            "digkiwi_dy_dx": g_list,
                        }
                    )

            # Check 180-degree kicks
            j180 = [(ky, kx) for (kx, ky) in jkicks[r0][2]]
            if name == "O":
                g180 = [(0, 0)]
            else:
                g180 = [(0, 0), [(1, 0), (0, 1), (-1, 0), (0, -1)][r0]]
            if j180 != g180:
                discrepancies.append(
                    {
                        "kind": "kick_180_mismatch",
                        "piece": name,
                        "from_rot": r0,
                        "jstris_dy_dx": j180,
                        "digkiwi_dy_dx": g180,
                    }
                )

    return {
        "discrepancy_count": len(discrepancies),
        "discrepancies": discrepancies,
    }


def replay_in_jstris_physics(trace_path: Path) -> dict:
    """Replay the trace using Jstris simulator.py's exact piece/kick/board rules."""
    with gzip.open(trace_path, "rt") as f:
        lines = [json.loads(line) for line in f]
    header = lines[0]
    turns = lines[1:-1]
    end = lines[-1]

    # Jstris coordinate system: matrix[0] is TOP (DigKiwi row 19), matrix[19] is BOTTOM (DigKiwi row 0)
    matrix = [[0] * 10 for _ in range(20)]
    deadline = [0] * 10
    garbage_height = 0
    remaining_garbage = 100
    spawned_garbage = 0

    hold_piece: str | None = None
    known_queue: list[str] = []
    bag_mask = 0x7F
    total_draws = 0
    piece_history: list[str] = []
    hole_history: list[int] = []

    kicks_used = Counter()
    rot180_uses = []
    non_trivial_kicks = []
    hold_count = 0
    max_stack_height = 0
    deadline_touched = False

    def check_intersection(pid: int, x: int, y: int, rot: int) -> bool:
        mat = PIECE_DEFS[pid]["blocks"][rot]
        for r in range(len(mat)):
            for c in range(len(mat[r])):
                if mat[r][c]:
                    if y + r >= 20:
                        return True
                    if x + c < 0 or x + c >= 10:
                        return True
                    if y + r >= 0 and matrix[y + r][x + c] > 0:
                        return True
        return False

    def spawn_piece(name: str) -> tuple[int, int, int, int]:
        pid = NAME_TO_JSTRIS_ID[name]
        pdef = PIECE_DEFS[pid]
        x, y = pdef["spawn"]
        rot = 0
        row_in_grid = pdef["blocks"][0][-y]
        if any(matrix[0][3 + c] and row_in_grid[c] for c in range(4)):
            y -= 1
        deadline_row = -(1 + y)
        if 0 <= deadline_row < 4:
            for c in range(4):
                if pdef["blocks"][rot][deadline_row][c] and deadline[x + c]:
                    raise AssertionError(f"Jstris spawn block-out for {name}")
        return pid, x, y, rot

    def rows_to_bitmasks() -> list[int]:
        out = []
        for dk_row in range(20):
            j_row = 19 - dk_row
            bits = 0
            for col in range(10):
                if matrix[j_row][col] > 0:
                    bits |= 1 << col
            out.append(bits)
        return out

    expected_new_garbage = 9
    for idx, rec in enumerate(turns):
        assert rec["turn"] == idx, f"Turn index mismatch at {idx}"
        assert rec["remaining"] == remaining_garbage, f"Remaining mismatch at {idx}"
        assert rec["hold"] == hold_piece, f"Hold mismatch at {idx}"

        # 1. Verify strict Next-5 reveal & 7-bag invariant
        visible = [rec["cur"]] + rec["q"]
        assert len(visible) == 6, f"Expected 6 visible pieces (cur+next5), got {len(visible)}"
        assert visible[: len(known_queue)] == known_queue, (
            f"Queue prefix mismatch at turn {idx}: {visible} vs {known_queue}"
        )
        for p in visible[len(known_queue) :]:
            bit = 1 << COLORS_ORDER.index(p)
            assert bag_mask & bit, f"7-bag violation at turn {idx}: {p} not in mask {bag_mask:07b}"
            bag_mask ^= bit
            if bag_mask == 0:
                bag_mask = 0x7F
            total_draws += 1
            piece_history.append(p)
        assert rec["draws"] == total_draws, f"Draws mismatch at turn {idx}"
        assert rec["mask"] == bag_mask, f"Bag mask mismatch at turn {idx}"

        # 2. Apply newly spawned garbage rows (from recorded bottom rows, verifying single hole & no consecutive duplicate)
        if expected_new_garbage > 0:
            for j in range(expected_new_garbage - 1, -1, -1):
                row_bits = rec["rows"][j]
                assert row_bits.bit_count() == 9, f"Garbage row not 9-of-10 at turn {idx}"
                hole_col = ((~row_bits) & 0x3FF).bit_length() - 1
                if hole_history:
                    assert hole_col != hole_history[-1], (
                        f"Consecutive identical garbage hole {hole_col} at turn {idx}"
                    )
                hole_history.append(hole_col)
                # Push garbage up in Jstris matrix
                deadline = list(matrix[0])
                for r in range(19):
                    matrix[r] = list(matrix[r + 1])
                matrix[19] = [0 if c == hole_col else 8 for c in range(10)]
                garbage_height += 1
                spawned_garbage += 1

        # Verify board bitmask & metadata match recorded state exactly
        assert rows_to_bitmasks() == rec["rows"], f"Board mismatch at turn {idx}"
        assert garbage_height == rec["g"], f"Garbage height mismatch at turn {idx}"
        assert spawned_garbage == rec["spawned"], f"Spawned count mismatch at turn {idx}"
        assert deadline == [0] * 10, f"Non-empty deadline at turn {idx}"
        assert rec["deadline"] == [" "] * 10

        occupied_rows = sum(1 for r in matrix if any(r))
        max_stack_height = max(max_stack_height, occupied_rows)

        # 3. Parse commands and simulate strictly in Jstris physics
        path_str = rec["path"]
        assert path_str.startswith("[") and path_str.endswith("]")
        cmds = path_str[1:-1].split(", ") if path_str != "[]" else []

        used_hold = False
        cur_name = visible[0]
        next_known = visible[1:]
        if cmds and cmds[0] == "Hold":
            used_hold = True
            hold_count += 1
            cmds = cmds[1:]
            if hold_piece is None:
                hold_piece = cur_name
                cur_name = next_known[0]
                next_known = next_known[1:]
            else:
                hold_piece, cur_name = cur_name, hold_piece
        assert "Hold" not in cmds, f"Multiple holds on turn {idx}"
        assert rec["selected"][4] == used_hold, f"selected.did_hold mismatch at turn {idx}"
        assert rec["selected"][0] == cur_name, f"selected.color mismatch at turn {idx}"

        pid, x, y, rot = spawn_piece(cur_name)
        for cmd in cmds:
            if cmd == "Left":
                assert not check_intersection(pid, x - 1, y, rot), f"Illegal Left at turn {idx}"
                x -= 1
            elif cmd == "Right":
                assert not check_intersection(pid, x + 1, y, rot), f"Illegal Right at turn {idx}"
                x += 1
            elif cmd == "SD":
                while not check_intersection(pid, x, y + 1, rot):
                    y += 1
            elif cmd in ("CW", "CCW", "Rot180"):
                dr = {"CW": 1, "CCW": -1, "Rot180": 2}[cmd]
                new_rot = (rot + dr) % 4
                kicks = PIECE_DEFS[pid]["kicks"][rot][dr]
                for k_idx, (kx, ky) in enumerate(kicks):
                    if not check_intersection(pid, x + kx, y - ky, new_rot):
                        kicks_used[(cur_name, cmd, rot, k_idx)] += 1
                        if k_idx > 0:
                            non_trivial_kicks.append(
                                {
                                    "turn": idx,
                                    "piece": cur_name,
                                    "cmd": cmd,
                                    "from_rot": rot,
                                    "to_rot": new_rot,
                                    "kick_idx": k_idx,
                                    "kx_ky": [kx, ky],
                                }
                            )
                        if cmd == "Rot180":
                            rot180_uses.append(
                                {
                                    "turn": idx,
                                    "piece": cur_name,
                                    "from_rot": rot,
                                    "kick_idx": k_idx,
                                    "kx_ky": [kx, ky],
                                }
                            )
                        x += kx
                        y -= ky
                        rot = new_rot
                        break
                else:
                    raise AssertionError(f"Rotation {cmd} failed in Jstris physics at turn {idx}")
            else:
                raise AssertionError(f"Unknown command {cmd} at turn {idx}")

        # Implicit Hard Drop
        while not check_intersection(pid, x, y + 1, rot):
            y += 1

        # Lock piece into matrix / deadline
        mat = PIECE_DEFS[pid]["blocks"][rot]
        locked_cells = []
        above_top = 0
        for r in range(len(mat)):
            for c in range(len(mat[r])):
                if mat[r][c]:
                    gy = y + r
                    gx = x + c
                    if 0 <= gy < 20:
                        assert matrix[gy][gx] == 0, f"Overlap on lock at turn {idx}"
                        matrix[gy][gx] = PIECE_DEFS[pid]["color"]
                        locked_cells.append((19 - gy, gx))
                    else:
                        above_top += 1
                        if gy == -1:
                            deadline[gx] = PIECE_DEFS[pid]["color"]
                            deadline_touched = True
        assert above_top < 4, f"Lock-out at turn {idx}"

        # Verify locked cells match `selected` (norm_i, norm_j, rot)
        min_dk_i = min(i for i, _ in locked_cells)
        min_dk_j = min(j for _, j in locked_cells)
        assert (min_dk_i, min_dk_j) == (rec["selected"][1], rec["selected"][2]), (
            f"Locked bbox mismatch at turn {idx}: {(min_dk_i, min_dk_j)} vs {rec['selected']}"
        )

        # Line clears (include deadline row shifting down if lines cleared)
        full_rows = [r for r in range(20) if all(v > 0 for v in matrix[r])]
        lines_cleared = len(full_rows)
        garbage_cleared = sum(1 for r in full_rows if r >= 20 - garbage_height)
        assert garbage_cleared <= 1, f"Cleared >1 garbage line at turn {idx}"
        if lines_cleared > 0:
            new_matrix = [matrix[r] for r in range(20) if r not in full_rows]
            # Shift deadline down if non-empty
            if any(deadline):
                new_matrix.insert(0, list(deadline))
                deadline = [0] * 10
            while len(new_matrix) < 20:
                new_matrix.insert(0, [0] * 10)
            matrix = new_matrix
            remaining_garbage -= garbage_cleared
            garbage_height -= garbage_cleared

        # Official Jstris 100L Cheese refill rule:
        # lines == 0 -> refill up to 9; lines > 0 and ds == 0 -> 0; ds > 0 and g < 3 -> 1
        unspawned = 100 - spawned_garbage
        if lines_cleared == 0:
            expected_new_garbage = min(unspawned, max(0, 9 - garbage_height))
        elif garbage_cleared == 0:
            expected_new_garbage = 0
        elif garbage_height < 3:
            expected_new_garbage = min(unspawned, 1)
        else:
            expected_new_garbage = 0

        known_queue = next_known

    assert remaining_garbage == 0, f"Did not clear all 100 garbage lines: remaining={remaining_garbage}"
    assert len(turns) == end["pieces"] == 159
    assert end["cleared"] == 100 and end["status"] == "finish"

    # Analyze first bag & hole distribution
    first_bag = piece_history[:7]
    first_two = tuple(first_bag[:2])
    violates_jstris_first_bag = first_two in (("S", "Z"), ("Z", "S"))
    edge_holes = sum(1 for h in hole_history if h in (0, 9))
    hole_counts = Counter(hole_history)

    return {
        "header": header,
        "end": end,
        "verified_turns": len(turns),
        "jstris_physics_exact_match": True,
        "hold_count": hold_count,
        "max_stack_height": max_stack_height,
        "deadline_touched": deadline_touched,
        "first_bag": "".join(first_bag),
        "violates_jstris_first_bag": violates_jstris_first_bag,
        "total_pieces_drawn": total_draws,
        "total_holes_spawned": len(hole_history),
        "edge_holes_count": edge_holes,
        "hole_col_counts": dict(sorted(hole_counts.items())),
        "rot180_total": len(rot180_uses),
        "rot180_kicked": sum(1 for x in rot180_uses if x["kick_idx"] > 0),
        "non_trivial_kicks_total": len(non_trivial_kicks),
        "non_trivial_kicks_by_type": dict(
            Counter((x["piece"], x["cmd"], x["from_rot"], x["kick_idx"]) for x in non_trivial_kicks)
            .most_common()
        ),
        "used_buggy_I_CW_1_to_2_kick4": any(
            x["piece"] == "I" and x["cmd"] == "CW" and x["from_rot"] == 1 and x["kick_idx"] == 4
            for x in non_trivial_kicks
        ),
    }


def audit_study_zip(zip_path: Path) -> dict:
    """Independently verify study.zip SHA-256, SHAKE256 seed stream, uniqueness, and batch stats."""
    zip_sha = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    with zipfile.ZipFile(zip_path) as zf:
        draw_meta = json.loads(zf.read("draw.json"))
        key_bytes = bytes.fromhex(draw_meta["key"])
        blind = json.loads(zf.read("blind.json"))
        blind_raw = hashlib.shake_256(b"flux-v1/-1/0/" + key_bytes).digest(8 * 64)
        blind_seeds = struct.unpack("<64Q", blind_raw)
        assert [str(s) for s in blind_seeds] == [g["seed"] for g in blind["games"]]

        all_seeds = set(blind_seeds)
        total_screened = 0
        total_counts = [0] * 14
        batch_pass_counts = []
        survivors = []
        winner_loc = None

        for b in range(1024):
            rep = json.loads(zf.read(f"{b:04}.json"))
            assert rep["batch"] == b
            b_pass = 0
            for p, panel in enumerate(rep["panels"]):
                domain = f"flux-v1/{b}/{p}/".encode()
                raw = hashlib.shake_256(domain + key_bytes).digest(8 * 8192)
                assert hashlib.sha256(raw).hexdigest() == panel["sha256"], f"SHA mismatch {b}/{p}"
                seeds = struct.unpack("<8192Q", raw)
                all_seeds.update(seeds)
                total_screened += 8192
                for i, c in enumerate(panel["counts"]):
                    total_counts[i] += c
                for s, g, d in panel["late"]:
                    if g == 13:
                        b_pass += 1
                        if s == 15818451016100473251:
                            idx = seeds.index(s)
                            winner_loc = {
                                "batch": b,
                                "part": p,
                                "index_in_part": idx,
                                "global_screened_index_0based": b * 32768 + p * 8192 + idx,
                                "gate": g,
                                "dug_at_112": d,
                            }
            batch_pass_counts.append(b_pass)
            survivors.extend(rep["games"])

        assert len(all_seeds) == 64 + 1024 * 32768, "Duplicate seed found!"

    # Check if winning seed's pieces/holes match block-stacker PRNG
    return {
        "study_zip_sha256": zip_sha,
        "draw_meta": draw_meta,
        "total_unique_seeds": len(all_seeds),
        "total_screened": total_screened,
        "gate_counts": total_counts,
        "survivor_count": len(survivors),
        "survivor_statuses": dict(Counter(g["status"] for g in survivors)),
        "blind_statuses": dict(Counter(g["status"] for g in blind["games"])),
        "winner_location": winner_loc,
        "batches_with_survivors": sum(1 for x in batch_pass_counts if x > 0),
        "max_survivors_in_one_batch": max(batch_pass_counts),
    }


def main() -> None:
    report = {
        "ruleset_audit": audit_ruleset_vs_jstris(),
        "jstris_replay_159": replay_in_jstris_physics(
            EVIDENCE_DIR / "15818451016100473251.jsonl.gz"
        ),
        "study_zip_audit": audit_study_zip(EVIDENCE_DIR / "study.zip"),
    }
    # Convert tuple keys to strings for JSON serialization
    report["jstris_replay_159"]["non_trivial_kicks_by_type"] = {
        str(k): v for k, v in report["jstris_replay_159"]["non_trivial_kicks_by_type"].items()
    }
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
