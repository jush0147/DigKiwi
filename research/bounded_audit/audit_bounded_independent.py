#!/usr/bin/env python3
"""Independent adversarial audit of research/kiwi-bounded-4pps:
1. Cross-check support/guideline.json AND support/test/srs-shape-table.json
   against jstris-replay-reconstructor's official Jstris kick/shape tables.
2. Independently replay all 900 blind games (144,848 turns) in study.zip
   using Jstris simulator.py's exact physics, checking:
   - Exact board, deadline, hold, queue, 7-bag, first-bag (no SZ/ZS), refill
   - Every landing mismatch or ignored input
   - Whether any game used the desynced I 1->2 kick #5
   - Exact Bound upper-bound values and session replay accounting
3. Exhaustive adversarial test of Bound (`supply`) across edge cases.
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

sys.path.insert(0, "/home/antigravity/jush0147/jstris-replay-reconstructor")
from jstris_replay.simulator import PIECE_DEFS  # noqa: E402

REPO = Path("/home/antigravity/jush0147/DigKiwi")
GUIDELINE = json.loads((REPO / "support/guideline.json").read_text())
SRS_TABLE = json.loads((REPO / "support/test/srs-shape-table.json").read_text())
NAME_TO_ID = {d["name"]: pid for pid, d in PIECE_DEFS.items()}
COLORS = "IOTSZJL"


def audit_tables() -> dict:
    guideline_diffs = []
    srs_table_diffs = []

    for name, pid in NAME_TO_ID.items():
        pdef = PIECE_DEFS[pid]
        jkicks = pdef["kicks"]
        gkicks = GUIDELINE["minos"][name]["kicks"]
        s_kt = SRS_TABLE["kick_tables"][SRS_TABLE["shapes"][name]["kt"]]

        for r0 in range(4):
            for dr, prefix in [(1, ">"), (-1, "<")]:
                r1 = (r0 + dr) % 4
                j_list = [(ky, kx) for (kx, ky) in jkicks[r0][dr]]
                g_list = [tuple(k) for k in gkicks.get(f"{prefix}{r1}", [[0, 0]])]
                s_list = [tuple(k) for k in s_kt.get(f"{r0}{r1}", [[0, 0]])]
                if j_list != g_list:
                    guideline_diffs.append(
                        {"piece": name, "from": r0, "to": r1, "jstris": j_list, "guideline": g_list}
                    )
                if j_list != s_list:
                    srs_table_diffs.append(
                        {"piece": name, "from": r0, "to": r1, "jstris": j_list, "srs_table": s_list}
                    )
    return {
        "guideline_vs_jstris_diffs": guideline_diffs,
        "srs_shape_table_vs_jstris_diffs": srs_table_diffs,
    }


def supply_ref(locks: int, held: str | None, queue: list[str], mask: int) -> int:
    known = ([held] if held is not None else []) + queue
    take = known[: locks + 1]
    unknown = locks + 1 - len(take)
    residual = mask.bit_count()
    later = max(0, unknown - residual)
    has_o = 1 if (mask & 2) else 0
    return min(
        locks,
        sum(c != "O" for c in take)
        + min(unknown, residual - has_o)
        + (later // 7) * 6
        + min(later % 7, 6),
    )


def audit_bound_soundness() -> dict:
    """Adversarial exhaustive test of supply_ref against explicit best-case sequence construction."""
    checked = 0
    for mask in range(1, 128):
        rem_pieces = [COLORS[i] for i in range(7) if (mask >> i) & 1]
        # Best-case future: put 'O' last in residual bag, then every future bag has 'O' last
        best_residual = sorted(rem_pieces, key=lambda c: c == "O")
        best_future = best_residual + list("ITSZJLO") * 10
        for held in (None, "O", "T"):
            for q in (
                ["I", "O", "T", "S", "Z", "J"],
                ["O", "O", "I", "J", "L", "T"],
                ["T", "S", "Z", "J", "L", "I"],
            ):
                for locks in range(0, 25):
                    # With `locks` locks and Hold, the player can access at most `locks + 1` source pieces
                    # (held + first `locks` of q if held is Some; or first `locks+1` of q if held is None).
                    pool = (([held] if held is not None else []) + q + best_future)[: locks + 1]
                    exact_max_non_o = min(locks, sum(c != "O" for c in pool))
                    got = supply_ref(locks, held, q, mask)
                    assert got == exact_max_non_o, (mask, held, q, locks, got, exact_max_non_o)
                    checked += 1
    return {"exhaustive_cases_checked": checked, "mismatches": 0}


def replay_game_jstris(raw_bytes: bytes) -> dict:
    lines = [json.loads(l) for l in gzip.decompress(raw_bytes).splitlines()]
    turns = lines[:-1]
    end = lines[-1]

    matrix = [[0] * 10 for _ in range(20)]
    deadline = [0] * 10
    g = 0
    remaining = 100
    spawned = 0
    hold_piece = None
    known_queue: list[str] = []
    bag_mask = 0x7F
    draws = 0
    expected_new = 9
    hole_history: list[int] = []
    mismatches = []
    ignored_inputs = 0
    used_i_1_2_kick4 = False

    def check_int(pid: int, x: int, y: int, rot: int) -> bool:
        mat = PIECE_DEFS[pid]["blocks"][rot]
        for r in range(len(mat)):
            for c in range(len(mat[r])):
                if mat[r][c]:
                    if y + r >= 20 or x + c < 0 or x + c >= 10:
                        return True
                    if y + r >= 0 and matrix[y + r][x + c] > 0:
                        return True
        return False

    def spawn(name: str) -> tuple[int, int, int, int, bool]:
        pid = NAME_TO_ID[name]
        pdef = PIECE_DEFS[pid]
        x, y = pdef["spawn"]
        rot = 0
        row_in_grid = pdef["blocks"][0][-y]
        if any(matrix[0][3 + c] and row_in_grid[c] for c in range(4)):
            y -= 1
        dl_row = -(1 + y)
        blocked = False
        if 0 <= dl_row < 4:
            for c in range(4):
                if pdef["blocks"][rot][dl_row][c] and deadline[x + c]:
                    blocked = True
                    break
        return pid, x, y, rot, blocked

    def rows_bits() -> list[int]:
        out = []
        for dk_r in range(20):
            jr = 19 - dk_r
            bits = 0
            for c in range(10):
                if matrix[jr][c] > 0:
                    bits |= 1 << c
            out.append(bits)
        return out

    topout = False
    for idx, rec in enumerate(turns):
        assert not topout
        assert rec["turn"] == idx and rec["remaining"] == remaining and rec["hold"] == hold_piece
        visible = [rec["cur"]] + rec["q"]
        assert len(visible) == 6 and visible[: len(known_queue)] == known_queue
        if idx == 0:
            assert tuple(visible[:2]) not in (("S", "Z"), ("Z", "S"))
        for p in visible[len(known_queue) :]:
            bit = 1 << COLORS.index(p)
            assert bag_mask & bit
            bag_mask = (bag_mask ^ bit) or 0x7F
            draws += 1
        assert rec["draws"] == draws and rec["mask"] == bag_mask
        assert rec["non_o_upper"] == supply_ref(161 - idx, hold_piece, visible, bag_mask)

        if expected_new > 0:
            for j in range(expected_new - 1, -1, -1):
                rb = rec["rows"][j]
                assert rb.bit_count() == 9
                hc = ((~rb) & 0x3FF).bit_length() - 1
                if hole_history:
                    assert hc != hole_history[-1]
                hole_history.append(hc)
                deadline = list(matrix[0])
                for r in range(19):
                    matrix[r] = list(matrix[r + 1])
                matrix[19] = [0 if c == hc else 8 for c in range(10)]
                g += 1
                spawned += 1

        assert rows_bits() == rec["rows"] and g == rec["g"] and spawned == rec["spawned"]
        dl_str = [0 if c == " " else 1 for c in rec["deadline"]]
        assert [1 if v else 0 for v in deadline] == dl_str

        cmds = rec["path"][1:-1].split(", ") if rec["path"] != "[]" else []
        cur_name = visible[0]
        next_known = visible[1:]
        swap = cmds[:1] == ["Hold"]
        assert rec["selected"][4] == swap
        if swap:
            cmds = cmds[1:]
            if hold_piece is None:
                hold_piece = cur_name
                cur_name = next_known[0]
                next_known = next_known[1:]
            else:
                hold_piece, cur_name = cur_name, hold_piece
        assert "Hold" not in cmds and rec["selected"][0] == cur_name

        pid, x, y, rot, blocked = spawn(cur_name)
        assert not blocked
        for cmd in cmds:
            if cmd == "Left":
                if not check_int(pid, x - 1, y, rot):
                    x -= 1
                else:
                    ignored_inputs += 1
            elif cmd == "Right":
                if not check_int(pid, x + 1, y, rot):
                    x += 1
                else:
                    ignored_inputs += 1
            elif cmd == "SD":
                while not check_int(pid, x, y + 1, rot):
                    y += 1
            else:
                dr = {"CW": 1, "CCW": -1, "Rot180": 2}[cmd]
                nr = (rot + dr) % 4
                kicks = PIECE_DEFS[pid]["kicks"][rot][dr]
                for ki, (kx, ky) in enumerate(kicks):
                    if not check_int(pid, x + kx, y - ky, nr):
                        if cur_name == "I" and cmd == "CW" and rot == 1 and ki == 4:
                            used_i_1_2_kick4 = True
                        x += kx
                        y -= ky
                        rot = nr
                        break
                else:
                    ignored_inputs += 1

        while not check_int(pid, x, y + 1, rot):
            y += 1

        mat = PIECE_DEFS[pid]["blocks"][rot]
        locked = []
        above = 0
        for r in range(len(mat)):
            for c in range(len(mat[r])):
                if mat[r][c]:
                    gy, gx = y + r, x + c
                    if 0 <= gy < 20:
                        assert matrix[gy][gx] == 0
                        matrix[gy][gx] = PIECE_DEFS[pid]["color"]
                    else:
                        above += 1
                        if gy == -1 and deadline[gx] == 0:
                            deadline[gx] = PIECE_DEFS[pid]["color"]
                    locked.append((19 - gy, gx))

        min_i = min(i for i, _ in locked)
        min_j = min(j for _, j in locked)
        if (min_i, min_j) != (rec["selected"][1], rec["selected"][2]):
            mismatches.append(
                {
                    "turn": idx,
                    "piece": cur_name,
                    "predicted": [rec["selected"][1], rec["selected"][2], rec["selected"][3]],
                    "actual": [min_i, min_j, rot],
                }
            )

        lock_out = above == 4
        # Line clear including deadline row
        dl_full = all(v > 0 for v in deadline)
        full_rows = [r for r in range(20) if all(v > 0 for v in matrix[r])]
        lines_cleared = len(full_rows) + (1 if dl_full else 0)
        garbage_cleared = sum(1 for r in full_rows if r >= 20 - g)
        assert garbage_cleared <= 1
        if dl_full:
            deadline = [0] * 10
        if full_rows:
            new_m = [matrix[r] for r in range(20) if r not in full_rows]
            if any(deadline):
                new_m.insert(0, list(deadline))
                deadline = [0] * 10
            while len(new_m) < 20:
                new_m.insert(0, [0] * 10)
            matrix = new_m
            remaining -= garbage_cleared
            g -= garbage_cleared

        unsp = 100 - spawned
        if lines_cleared == 0:
            expected_new = min(unsp, max(0, 9 - g))
        elif garbage_cleared == 0:
            expected_new = 0
        elif g < 3:
            expected_new = min(unsp, 1)
        else:
            expected_new = 0

        known_queue = next_known
        # Check next-turn topout if garbage pushes into deadline
        if lock_out:
            topout = True
        else:
            # Simulate push of expected_new blank rows (only top rows matter for spawn)
            if expected_new > 0:
                next_dl = list(matrix[expected_new - 1])
                next_top = list(matrix[expected_new]) if expected_new < 20 else [0] * 10
            else:
                next_dl = list(deadline)
                next_top = list(matrix[0])
            pid_n = NAME_TO_ID[known_queue[0]]
            pdef_n = PIECE_DEFS[pid_n]
            nx, ny = pdef_n["spawn"]
            rig = pdef_n["blocks"][0][-ny]
            if any(next_top[3 + c] and rig[c] for c in range(4)):
                ny -= 1
            dl_r = -(1 + ny)
            if 0 <= dl_r < 4 and any(pdef_n["blocks"][0][dl_r][c] and next_dl[nx + c] for c in range(4)):
                topout = True

    assert topout == (end["status"] == "topout")
    assert len(turns) == end["pieces"] <= 161 and 100 - remaining == end["cleared"]
    return {
        "arm": end["arm"],
        "seed": end["seed"],
        "pieces": len(turns),
        "cleared": 100 - remaining,
        "status": end["status"],
        "mismatches": mismatches,
        "ignored_inputs": ignored_inputs,
        "used_i_1_2_kick4": used_i_1_2_kick4,
    }


def main() -> None:
    tables = audit_tables()
    bound = audit_bound_soundness()

    zip_path = REPO / "research/bounded/results/study.zip"
    games_by_arm = Counter()
    locks_by_arm = Counter()
    all_mismatches = []
    any_ignored = []
    i_kick4_games = []

    with zipfile.ZipFile(zip_path) as zf:
        for name in sorted(zf.namelist()):
            if name.startswith("blind-") and name.endswith(".jsonl.gz"):
                res = replay_game_jstris(zf.read(name))
                games_by_arm[res["arm"]] += 1
                locks_by_arm[res["arm"]] += res["pieces"]
                if res["mismatches"]:
                    all_mismatches.append({"file": name, "seed": res["seed"], "arm": res["arm"], "mismatches": res["mismatches"]})
                if res["ignored_inputs"]:
                    any_ignored.append({"file": name, "ignored": res["ignored_inputs"]})
                if res["used_i_1_2_kick4"]:
                    i_kick4_games.append(name)

    report = {
        "tables_audit": tables,
        "bound_soundness": bound,
        "blind_900_jstris_replay": {
            "games_by_arm": dict(games_by_arm),
            "locks_by_arm": dict(locks_by_arm),
            "total_locks_verified": sum(locks_by_arm.values()),
            "landing_mismatches": all_mismatches,
            "ignored_input_games": any_ignored,
            "games_using_I_CW_1_2_kick4": i_kick4_games,
        },
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
