#!/usr/bin/env python3
"""Check saved observations, bag transitions, paired entries and lock accounting."""

import argparse
from collections import Counter
import gzip
import json
from pathlib import Path


LETTERS = "IOTSZJL"
LEGAL_INPUTS = {"Hold", "Left", "Right", "CW", "CCW", "Rot180", "SD", "HD"}


def audit_game(game):
    seen = []
    bag = set(LETTERS)
    previous = None
    garbage_after = spawned_after = normal_after = None
    rotations = 0
    empty_holds = 0
    target = 100 if game["task"] == "100" else 9
    prefix = game["roll_in"]
    turns = game["turns"]

    def reveal(obs):
        nonlocal previous
        queue = obs["current_and_next_five"]
        assert len(queue) == 6
        if previous is None:
            assert set(queue[:2]) != {"S", "Z"}
            new_pieces = queue
        else:
            assert previous["current_and_next_five"][1:] == queue[:-1]
            new_pieces = queue[-1:]
        for piece in new_pieces:
            assert piece in bag
            bag.remove(piece)
            if not bag:
                bag.update(LETTERS)
        seen.extend(new_pieces)
        assert obs["revealed"] == len(seen)
        assert obs["bag_mask"] == sum(1 << LETTERS.index(piece) for piece in bag)
        previous = obs

    history = prefix + turns
    total = 100 if prefix else target
    for index, turn in enumerate(history):
        obs = turn["before"]
        if prefix and index == len(prefix):
            total = obs["spawned"]
            assert obs["garbage"] == 9
        initial = index == 0
        if initial:
            assert obs["hold"] is None
            assert obs["garbage"] == obs["spawned"] == 9
        else:
            assert obs["garbage"] == garbage_after
            assert obs["spawned"] == spawned_after
        board = obs["board_bottom_up"]
        g = obs["garbage"]
        assert 0 <= g <= 9
        assert all(row.count("G") == 9 for row in board[:g])
        assert all("G" not in row for row in board[g:])
        holes = [row.index(".") for row in board[:g]]
        assert all(a != b for a, b in zip(holes, holes[1:]))
        if previous is not None:
            assert obs["hold"] == hold_after
        reveal(obs)
        inputs = turn["inputs"]
        assert inputs[-1] == "HD" and inputs.count("HD") == 1
        assert set(inputs) <= LEGAL_INPUTS
        assert "Hold" not in inputs[1:]
        rotations += inputs.count("Rot180")
        hold_after = obs["hold"]
        if inputs[0] == "Hold":
            hold_after = obs["current_and_next_five"][0]
        hold_obs = turn["after_empty_hold"]
        if hold_obs is not None:
            empty_holds += 1
            assert inputs[0] == "Hold" and obs["hold"] is None
            assert hold_obs["hold"] == hold_after
            for field in ("board_bottom_up", "deadline", "garbage", "spawned"):
                assert hold_obs[field] == obs[field]
            reveal(hold_obs)
        elif inputs[0] == "Hold":
            assert obs["hold"] is not None

        lines, ds, added = (turn[name] for name in ("lines", "dug", "added"))
        g_after_clear = g - ds
        assert 0 <= ds <= min(lines, g)
        want = 9 - g_after_clear if lines == 0 else int(ds > 0 and g_after_clear < 3)
        assert added == min(want, total - obs["spawned"])
        spawned_after = obs["spawned"] + added
        garbage_after = g_after_clear + added
        normal_before = sum(cell in LETTERS for row in board for cell in row)
        if normal_after is not None:
            assert normal_before == normal_after
        normal_after = turn["ordinary_cells_after"]
        if not obs["deadline"].strip() and index + 1 < len(history):
            after_deadline = history[index + 1]["before"]["deadline"]
            if not after_deadline.strip():
                assert normal_before + 4 == normal_after + ds + 10 * (lines - ds)

    assert game["dug"] == sum(turn["dug"] for turn in turns)
    if game["finish"] == "finished":
        assert game["dug"] == target
    if game["finish"] == "piece_cap":
        assert len(turns) == game["cap"]
    entry = turns[0]["before"]
    assert entry["garbage"] == 9
    assert (entry["hold"] is not None or not prefix) or all(
        turn["inputs"][0] != "Hold" for turn in prefix
    )
    if prefix:
        assert any(cell in LETTERS for row in entry["board_bottom_up"] for cell in row)
    return entry, len(prefix) + len(turns), rotations, empty_holds


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", type=Path, nargs="+")
    args = parser.parse_args()
    counts = Counter()
    starts = {}
    for path in args.files:
        read = gzip.open if path.suffix == ".gz" else open
        with read(path, "rt") as raw:
            for line in raw:
                game = json.loads(line)
                try:
                    entry, locks, rotations, empty_holds = audit_game(game)
                    scenario = game["task"], game["seed"]
                    assert starts.setdefault(scenario, entry) == entry
                except AssertionError as error:
                    identity = {key: game[key] for key in ("task", "seed", "profile", "debt", "gate")}
                    raise AssertionError(f"{path}: {identity}") from error
                counts.update(games=1, locks_with_roll_in=locks, rotations_180=rotations,
                              empty_holds=empty_holds)
    print(json.dumps(dict(counts), indent=2))


if __name__ == "__main__":
    main()
