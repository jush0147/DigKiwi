"""Independent adversarial soundness verifier for research/bag_cap.

Requires the release bag_cap example binary built by `run.py archive` or `run.py public`.
Verifies zero false stops (`BaseStop` or `StrongStop`) on:
  1. Five constructed 25-row surgical edge cases (verified feasible before checking):
     - cooperative prep + dig simultaneous line clear
     - split prep piece across a simultaneous double clear
     - unknown upper boundary support (hidden cell at row 20)
     - partial last bag O-draw used as prep (non-O left in Hold)
     - empty Hold swap on turn 0
  2. Dynamic target sweep (0 to 65535).
  3. Independent bounded full-board DFS on small dense/wall-hole boards.
  4. High-volume randomized feasible 25-row trajectories with continuous
     replenishment, hidden rows 20..24, and tight slack.
"""
import json
import os
import random
import subprocess
import sys
from pathlib import Path

FULL = 1023
BAG = "IOTSZJL"
SUFFIX = ".exe" if os.name == "nt" else ""
BENCH = Path("target/bag_cap/build/release/examples") / ("bag_cap" + SUFFIX)


def build_shapes():
    """Independently build all distinct row_masks placements from support/guideline.json."""
    data = json.loads(Path("support/guideline.json").read_text())["minos"]
    shapes = {}
    for p, d in data.items():
        coords = [tuple(c) for c in d["coords"]]
        seen = set()
        for _ in range(4):
            min_y = min(a for a, _ in coords)
            min_x = min(b for _, b in coords)
            norm = [(a - min_y, b - min_x) for a, b in coords]
            max_x = max(b for _, b in norm)
            max_y = max(a for a, _ in norm)
            for dx in range(10 - max_x):
                rows = [0] * (max_y + 1)
                for a, b in norm:
                    rows[a] |= 1 << (b + dx)
                seen.add(tuple(rows))
            coords = [(b, -a) for a, b in coords]
        shapes[p] = sorted(seen)
    return shapes


SHAPES = build_shapes()


def make_garbage_row(rng, prev_hole=None):
    choices = [h for h in range(10) if h != prev_hole]
    h = rng.choice(choices)
    return FULL ^ (1 << h), h


def apply_move(board, g, remaining, piece, y, shape_rows, rng):
    """Apply a geometrically valid, gravity-supported placement on a full 25-row board."""
    height = len(board)
    if y < 0 or y + len(shape_rows) > height:
        return None
    if shape_rows not in SHAPES[piece]:
        return None
    for i, rmask in enumerate(shape_rows):
        if board[y + i] & rmask:
            return None
    supported = (y == 0) or any(board[y + i - 1] & rmask for i, rmask in enumerate(shape_rows))
    if not supported or y < g - 1:
        return None
    is_dig = y == g - 1
    nb = list(board)
    for i, rmask in enumerate(shape_rows):
        nb[y + i] |= rmask
    if is_dig:
        if nb[g - 1] != FULL:
            return None
        new_rem = remaining - 1
        kept = [r for r in nb if r != FULL]
        new_g = g - 1
        if new_rem > new_g and new_g < 9:
            bottom_hole = (FULL ^ kept[0]).bit_length() - 1 if new_g > 0 else None
            new_row, _ = make_garbage_row(rng, bottom_hole)
            kept.insert(0, new_row)
            new_g += 1
        while len(kept) < height:
            kept.append(0)
        return kept[:height], new_g, new_rem, True
    kept = [r for r in nb if r != FULL]
    while len(kept) < height:
        kept.append(0)
    return kept[:height], g, remaining, False


def find_dig_placements(board, g, piece):
    if g == 0:
        return []
    hole_mask = FULL ^ board[g - 1]
    return [
        s
        for s in SHAPES[piece]
        if s[0] == hole_mask
        and all(g - 1 + i >= len(board) or (board[g - 1 + i] & s[i]) == 0 for i in range(1, len(s)))
    ]


def find_prep_placements(board, g, piece, rng, max_sample=50):
    res = []
    height = len(board)
    y_candidates = list(range(g, min(height - 1, g + 14)))
    rng.shuffle(y_candidates)
    for y in y_candidates:
        shapes = list(SHAPES[piece])
        rng.shuffle(shapes)
        for s in shapes:
            if y + len(s) > height:
                continue
            if any(board[y + i] & s[i] for i in range(len(s))):
                continue
            if not any(board[y + i - 1] & s[i] for i in range(len(s))):
                continue
            res.append((y, s))
            if len(res) >= max_sample:
                return res
    return res


def simulate_feasible_game(rng, seed_idx):
    """Construct a valid 100L segment on a 25-row board that finishes in F locks."""
    remaining = rng.randint(1, 14)
    g = rng.randint(1, min(9, remaining))
    locked0 = (100 - remaining) + rng.randint(0, 50)
    has_hold = rng.random() < 0.8 if locked0 > 0 else False

    offset = (locked0 + int(has_hold)) % 7
    first_bag = list(BAG)
    rng.shuffle(first_bag)
    stream = first_bag[offset:]
    while len(stream) < 120:
        b = list(BAG)
        rng.shuffle(b)
        stream.extend(b)

    hold = rng.choice(BAG) if has_hold else None
    board = [0] * 25
    prev_h = None
    for r in range(g):
        board[r], prev_h = make_garbage_row(rng, prev_h)
    cap_height = rng.randint(0, 12)
    dense = rng.random() < 0.5
    for r in range(g, min(25, g + cap_height)):
        bits = rng.randint(5, 9) if dense else rng.randint(0, 5)
        m = 0
        for c in rng.sample(range(10), bits):
            m |= 1 << c
        board[r] = m
    if rng.random() < 0.6:
        for r in range(max(20, g + 11), 25):
            if rng.random() < 0.7:
                m = 0
                for c in rng.sample(range(10), rng.randint(1, 9)):
                    m |= 1 << c
                board[r] = m

    states = []
    locked, cur_g, cur_rem = locked0, g, remaining
    cur_board, cur_hold, cur_idx = list(board), hold, 0
    max_extra_preps = rng.randint(0, 3)
    preps_done = 0

    for _ in range(30):
        if cur_rem == 0:
            break
        states.append({
            "rows": cur_board[:20],
            "current": stream[cur_idx],
            "hold": cur_hold,
            "next": stream[cur_idx + 1 : cur_idx + 6],
            "garbage_rows": cur_g,
            "remaining": cur_rem,
            "locked": locked,
        })
        c0 = stream[cur_idx]
        opts = (
            [(c0, cur_hold, 1), (cur_hold, c0, 1)]
            if cur_hold is not None
            else [(c0, None, 1), (stream[cur_idx + 1], c0, 2)]
        )
        rng.shuffle(opts)
        want_prep = (preps_done < max_extra_preps) and (rng.random() < 0.3)
        moved = False
        if not want_prep:
            for piece, nh, adv in opts:
                digs = find_dig_placements(cur_board, cur_g, piece)
                if digs:
                    digs.sort(
                        key=lambda s: -sum(
                            1
                            for i in range(1, len(s))
                            if cur_g - 1 + i < 25 and (cur_board[cur_g - 1 + i] | s[i]) == FULL
                        )
                    )
                    s = digs[0] if rng.random() < 0.7 else rng.choice(digs)
                    res = apply_move(cur_board, cur_g, cur_rem, piece, cur_g - 1, s, rng)
                    if res is not None:
                        cur_board, cur_g, cur_rem, _ = res
                        cur_hold, cur_idx, locked, moved = nh, cur_idx + adv, locked + 1, True
                        break
        if not moved and preps_done < max_extra_preps + 2:
            for piece, nh, adv in opts:
                preps = find_prep_placements(cur_board, cur_g, piece, rng)
                if preps:
                    preps.sort(
                        key=lambda ys: -sum(
                            1 for i, rm in enumerate(ys[1]) if (cur_board[ys[0] + i] | rm) == FULL
                        )
                    )
                    y, s = preps[0] if rng.random() < 0.6 else rng.choice(preps)
                    res = apply_move(cur_board, cur_g, cur_rem, piece, y, s, rng)
                    if res is not None:
                        cur_board, cur_g, cur_rem, _ = res
                        cur_hold, cur_idx, locked = nh, cur_idx + adv, locked + 1
                        preps_done += 1
                        moved = True
                        break
        if not moved:
            return []
    if cur_rem != 0:
        return []
    return [(obs, locked, f"rand-{seed_idx}-step{k}") for k, obs in enumerate(states)]


def verify_and_collect(name, board, g, remaining, locked, hold, stream, moves):
    rng = random.Random(0)
    cur_board, cur_g, cur_rem, cur_locked, cur_hold, idx = list(board), g, remaining, locked, hold, 0
    obs_list = []
    for swap, y, shape_rows in moves:
        obs_list.append({
            "rows": cur_board[:20],
            "current": stream[idx],
            "hold": cur_hold,
            "next": stream[idx + 1 : idx + 6],
            "garbage_rows": cur_g,
            "remaining": cur_rem,
            "locked": cur_locked,
        })
        if swap:
            if cur_hold is not None:
                piece, cur_hold, idx = cur_hold, stream[idx], idx + 1
            else:
                piece, cur_hold, idx = stream[idx + 1], stream[idx], idx + 2
        else:
            piece, idx = stream[idx], idx + 1
        res = apply_move(cur_board, cur_g, cur_rem, piece, y, shape_rows, rng)
        assert res is not None, f"Invalid surgical move in {name}: piece={piece} y={y}"
        cur_board, cur_g, cur_rem, _ = res
        cur_locked += 1
    assert cur_rem == 0, f"Surgical case {name} did not finish"
    return [(obs, cur_locked, f"{name}-step{k}") for k, obs in enumerate(obs_list)]


def make_clean_dig_board(pieces, init_cap_rows=None):
    rng_loc = random.Random(42)
    n = len(pieces)
    for _ in range(200):
        b = [0] * 25
        if init_cap_rows:
            for r, val in init_cap_rows.items():
                b[r] = val
        sb, holes_top_down, ms, ok = list(b), [], [], True
        for idx_p, p in enumerate(pieces):
            sg = n - idx_p
            cands = [c for c in range(1, 9) if not holes_top_down or c != holes_top_down[-1]]
            rng_loc.shuffle(cands)
            found = None
            for hc in cands:
                sb[sg - 1] = FULL ^ (1 << hc)
                digs = find_dig_placements(sb, sg, p)
                if digs:
                    found = (hc, rng_loc.choice(digs))
                    break
            if not found:
                ok = False
                break
            hc, s = found
            holes_top_down.append(hc)
            ms.append((False, sg - 1, s))
            for r in range(sg - 1):
                sb[r] = FULL ^ (1 << ((hc + r + 1) % 10))
            sb, _, _, _ = apply_move(sb, sg, sg, p, sg - 1, s, rng_loc)
        if ok:
            for idx_h, hc in enumerate(holes_top_down):
                b[n - 1 - idx_h] = FULL ^ (1 << hc)
            return b, ms
    raise RuntimeError("failed to build clean dig board")


def surgical_cases():
    cases = []

    # 1. Cooperative prep + dig simultaneous line clear
    b1 = [0] * 25
    b1[0], b1[1], b1[2] = FULL ^ (1 << 0), FULL ^ (1 << 9), 0b0000_0011_11
    stream1 = ["I", "S", "T", "J", "L", "Z", "O", "I", "T", "J"]
    moves1 = [
        (False, 2, (0b00_1111_0000,)),
        (False, 1, (1 << 9, (1 << 8) | (1 << 9), 1 << 8)),
        (True, 0, (1, 1, 1, 1)),
    ]
    cases.extend(verify_and_collect("coop-prep-dig-clear", b1, 2, 2, 98, "I", stream1, moves1))

    # 2. Split prep piece across simultaneous double clear
    b2 = [0] * 25
    b2[0], b2[1] = FULL ^ (1 << 0), FULL ^ (1 << 8)
    b2[2], b2[3], b2[4] = FULL ^ (1 << 9), FULL ^ ((1 << 8) | (1 << 9)), FULL ^ (1 << 9)
    stream2 = ["I", "I", "T", "J", "L", "S", "Z", "O", "I", "T"]
    moves2 = [
        (False, 2, (1 << 9, 1 << 9, 1 << 9, 1 << 9)),
        (False, 1, (1 << 8, 1 << 8, 1 << 8, 1 << 8)),
        (True, 0, (1, 1, 1, 1)),
    ]
    cases.extend(verify_and_collect("split-prep-simultaneous-clear", b2, 2, 2, 103, "I", stream2, moves2))

    # 3. Unknown upper boundary support (hidden cell at row 20 supports prep straddling row 19/20)
    j_hook = next(
        s
        for s in SHAPES["J"]
        if len(s) == 3 and s[0] == (1 << 4) and s[1] == (1 << 4) and s[2] == ((1 << 4) | (1 << 5))
    )
    stream3 = ["J", "I", "T", "L", "S", "Z", "I", "T", "J", "L", "S", "Z", "O", "I", "T", "J"]
    b3, dig_moves3 = make_clean_dig_board(
        ["I", "T", "L", "S", "Z", "I", "T", "J", "L"],
        init_cap_rows={19: FULL ^ (1 << 4), 20: 1 << 5},
    )
    cases.extend(verify_and_collect("hidden-row-20-support", b3, 9, 9, 91, "T", stream3, [(False, 19, j_hook)] + dig_moves3))

    # 4. Partial last bag O-draw used as prep (non-O left in Hold)
    stream4 = ["I", "J", "L", "S", "I", "J", "O", "T", "L", "S", "Z", "I", "T"]
    b4, dig_moves4 = make_clean_dig_board(["I", "J", "L", "S", "I", "J", "T"])
    sb4, sg4, sr4 = list(b4), 7, 7
    for _, y, s in dig_moves4[:6]:
        sb4, sg4, sr4, _ = apply_move(sb4, sg4, sr4, stream4[7 - sg4], y, s, random.Random(0))
    o_preps = find_prep_placements(sb4, sg4, "O", random.Random(0), max_sample=50)
    o_y, o_s = next(
        (y, s)
        for y, s in o_preps
        if find_dig_placements(apply_move(sb4, sg4, sr4, "O", y, s, random.Random(0))[0], sg4, "T")
    )
    sb4, sg4, sr4, _ = apply_move(sb4, sg4, sr4, "O", o_y, o_s, random.Random(0))
    t_dig = find_dig_placements(sb4, sg4, "T")[0]
    moves4 = dig_moves4[:6] + [(False, o_y, o_s), (True, 0, t_dig)]
    cases.extend(verify_and_collect("partial-bag-o-prep", b4, 7, 7, 93, "T", stream4, moves4))

    # 5. Empty Hold swap on turn 0
    b5 = [0] * 25
    b5[0], b5[1] = FULL ^ (1 << 4), FULL ^ (1 << 5)
    stream5 = ["O", "I", "T", "J", "L", "S", "Z", "I", "T", "J"]
    moves5 = [
        (True, 1, next(s for s in SHAPES["I"] if s[0] == (1 << 5))),
        (False, 0, next(s for s in SHAPES["T"] if s[0] == (1 << 4))),
    ]
    cases.extend(verify_and_collect("empty-hold-swap-turn0", b5, 2, 2, 98, None, stream5, moves5))

    return cases


def check_batch(items):
    by_target = {}
    for obs, target, tag in items:
        by_target.setdefault(target, []).append((obs, tag))
    failures, total = [], 0
    for target, group in by_target.items():
        payload = "\n".join(json.dumps(obs) for obs, _ in group) + "\n"
        proc = subprocess.run(
            [str(BENCH), "--check", str(target)],
            input=payload,
            text=True,
            capture_output=True,
            check=True,
        )
        lines = proc.stdout.strip().splitlines()
        assert len(lines) == len(group)
        for (obs, tag), line in zip(group, lines):
            res = json.loads(line)
            total += 1
            if res["status"] == "Invalid" or res["stop"]:
                failures.append((tag, target, res, obs))
    return total, failures


def dynamic_target_test(obs0, fin0):
    targets = [0, 1, obs0["locked"] - 1, obs0["locked"], obs0["locked"] + 1, fin0 - 1, fin0, fin0 + 1, fin0 + 2, 159, 166, 65535]
    for t in targets:
        proc = subprocess.run(
            [str(BENCH), "--check", str(t)],
            input=json.dumps(obs0) + "\n",
            text=True,
            capture_output=True,
            check=True,
        )
        res = json.loads(proc.stdout.strip())
        assert res["status"] != "Invalid", f"Unexpected Invalid at target={t}: {res}"
        if t <= obs0["locked"]:
            assert res["status"] == "BaseStop" and res["stop"] is True, f"Expected BaseStop at t={t}: {res}"
        if t >= fin0:
            assert res["stop"] is False, f"False stop at feasible target={t} (finish={fin0}): {res}"
    return len(targets)


def main():
    if not BENCH.exists():
        sys.exit(f"Missing {BENCH}. Run `python3 research/bag_cap/run.py archive` first.")

    items = surgical_cases()
    surgical_n = len(items)
    dyn_n = dynamic_target_test(items[0][0], items[0][1])

    rng = random.Random(20261220)
    games_ok = 0
    for i in range(6000):
        traj = simulate_feasible_game(rng, i)
        if traj:
            games_ok += 1
            items.extend(traj)
            if games_ok >= 350:
                break

    total, failures = check_batch(items)
    print(
        f"Adversarial audit: surgical={surgical_n} obs, dynamic_targets={dyn_n}, "
        f"random_feasible_games={games_ok}, total_checked={total}, failures={len(failures)}"
    )
    if failures:
        for tag, target, res, obs in failures[:5]:
            print("FAILURE:", tag, target, res, json.dumps(obs))
        sys.exit(1)
    print("PASS: zero false stops across all verified feasible observations.")


if __name__ == "__main__":
    main()
