"""Offline checks for Flux results. This code never participates in decisions.

Validate seed stream membership and replay the actual commands, using only
the observed reveals to update the board. No PRNG reconstruction is needed.
Run from the repository root with assertions enabled, Python 3.10+.
"""
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import struct
import sys
import zipfile

import run
from run import BASE, BLIND, SIZE, WORKERS, draw

RULES = json.loads(Path("support/guideline.json").read_text())["minos"]
COLORS = "IOTSZJL"
FULL = 1023
GATES = {
    0: 1450, 3: 3140, 9: 6610, 15: 9950, 22: 14000, 32: 20000, 42: 26000,
    54: 32800, 65: 39500, 76: 46200, 88: 53200, 100: 60300, 112: 67300,
}


def cells(kind, turn):
    coords = RULES[kind]["coords"]
    for _ in range(turn % 4):
        coords = [(RULES[kind]["width"] - 1 - x, y) for y, x in coords]
    return coords


def lock(board, kind, commands, selected):
    rule = RULES[kind]
    y, x = rule["spawn"]
    rotation = 0

    def valid(y, x, rot):
        return all(0 <= x+j < 10 and y+i >= 0 and
                   (y+i >= 20 or not (board[y+i] >> (x+j) & 1))
                   for i, j in cells(kind, rot))

    # All these games stay below the deadline.
    assert valid(y, x, 0)
    for cmd in commands + ["HD"]:
        if cmd in ("SD", "HD"):
            while valid(y-1, x, rotation):
                y -= 1
        elif cmd in ("Left", "Right"):
            x += 1 if cmd == "Right" else -1
            assert valid(y, x, rotation)
        else:
            new = (rotation + {"CW": 1, "CCW": -1, "Rot180": 2}[cmd]) % 4
            if cmd == "Rot180":
                kicks = [(0, 0)]
                if kind != "O":
                    kicks.append([(1, 0), (0, 1), (-1, 0), (0, -1)][rotation])
            else:
                key = (">" if cmd == "CW" else "<") + str(new)
                kicks = rule["kicks"].get(key, [(0, 0)])
            for dy, dx in kicks:
                if valid(y+dy, x+dx, new):
                    y, x, rotation = y+dy, x+dx, new
                    break
            else:
                raise AssertionError((kind, cmd, x, y))
    actual = {(y+i, x+j) for i, j in cells(kind, rotation)}
    color, min_y, min_x, rot, _, _ = selected
    assert kind == color
    expected = cells(color, rot)
    y0, x0 = map(min, zip(*expected))
    assert actual == {(min_y+i-y0, min_x+j-x0) for i, j in expected}
    for i, j in actual:
        assert i < 20 and not board[i] >> j & 1
        board[i] |= 1 << j


def upper(left, hold, visible, mask):
    # Total source supply inclusive of the option remaining at the end.
    known = ([hold] if hold else []) + visible
    take = known[:left+1]
    unknown = left + 1 - len(take)
    missing = [COLORS[i] for i in range(7) if mask >> i & 1]
    best = sorted(missing, key=lambda c: c == "O") + list("ITSZJLO") * 24
    return min(left, sum(c != "O" for c in take + best[:unknown]))


def verify_game(trace, game, prefix=None):
    assert hashlib.sha256(trace).hexdigest() == game["sha256"]
    header, *records, end = map(json.loads, gzip.decompress(trace).splitlines())
    assert header["seed"] == game["seed"] and header["panel"] == "margin"
    assert header["source"] == "uniform" and header["limit"] == 161
    assert header["cache"] == "on" and not header["audit"]
    assert all(game[k] == v for k, v in end.items())
    board, g, remaining, new = [0]*20, 0, 100, 9
    known, hold, bag, draws = [], None, 127, 0
    locks = 0
    for line in records:
        rec = line.get("stop", line)
        assert locks == rec["turn"] and remaining == rec["remaining"]
        assert rec["hold"] == hold and rec["deadline"] == [" "]*10
        visible = [rec["cur"]] + rec["q"]
        assert len(visible) == 6 and visible[:len(known)] == known
        for c in visible[len(known):]:
            bit = 1 << COLORS.index(c)
            assert bag & bit
            bag = (bag ^ bit) or 127
            draws += 1
        assert draws == rec["draws"] and bag == rec["mask"]
        assert new == 0 or not any(board[-new:])
        board = (rec["rows"][:new] + board)[:20]
        g += new
        assert board == rec["rows"] and g == rec["g"]
        assert rec["spawned"] == 100 - remaining + g
        assert 1 <= g <= min(remaining, 9)
        assert all(r.bit_count() == 9 for r in board[:g])
        assert all(board[i] != board[i-1] for i in range(1, g))
        limit = upper(161-locks, hold, visible, bag)
        assert rec["non_o_upper"] == limit
        if "stop" in line:
            assert limit < remaining and line == records[-1] and end["status"] == "excluded"
            break
        assert limit >= remaining
        assert any(s[0] == "flux" for s in rec["profile"]["stages"])
        if prefix is not None and locks in GATES:
            extension = (bag.bit_count() == 1) - (hold is None)
            estimate = 1000 * (101 - remaining) - rec["selected"][5] - extension * 510
            assert estimate >= GATES[locks]
            if locks == 112:
                assert 100 - remaining == prefix
        cmd = rec["path"][1:-1].split(", ") if rec["path"] != "[]" else []
        swap = cmd[:1] == ["Hold"]
        assert rec["selected"][4] == swap
        piece, *known = visible
        if swap:
            hold, piece = piece, hold or known.pop(0)
            cmd.pop(0)
        assert "Hold" not in cmd
        lock(board, piece, cmd, rec["selected"])
        digs, count = board[:g].count(FULL), board.count(FULL)
        assert digs <= 1
        board = [r for r in board if r != FULL] + [0]*count
        remaining -= digs
        g -= digs
        new = min(remaining-g, 9-g if not count else int(digs and g < 3))
        locks += 1
    assert end["pieces"] == locks and end["cleared"] == 100-remaining
    assert end["status"] == ("finish" if remaining == 0 else "excluded")
    assert remaining == 0 or "stop" in records[-1]
    assert prefix is None or locks > 112
    assert locks <= 161
    return locks


def verify(directory, screener=None):
    manifest = json.loads((directory / "draw.json").read_text())
    key = manifest["key"]
    assert manifest["batch"] == SIZE * WORKERS and manifest["blind"] == BLIND
    assert manifest["base"] == BASE and len(bytes.fromhex(key)) == 32
    names = [p.name for p in directory.iterdir()]
    batches = sorted(n for n in names if n.endswith(".json") and n[:-5].isdigit())
    assert batches == [f"{i:04}.json" for i in range(len(batches))]
    assert len(batches) <= 1024
    paths = [directory / name for name in ["blind.json", *batches]]
    locks = 0
    counts = [0]*14
    games = []
    seconds = wins = 0
    for batch, path in enumerate(paths, -1):
        assert wins < 2
        report = json.loads(path.read_text())
        assert report["batch"] == batch
        seconds += report["cpu_s"]
        prefixes = {}
        if batch == -1:
            assert not report["panels"]
            seeds = struct.unpack(f"<{BLIND}Q", draw(key, -1, 0, BLIND))
        else:
            seeds = []
            assert len(report["panels"]) == WORKERS
            winners = {int(g["seed"]) for g in report["games"] if g["status"] == "finish"}
            for part, panel in enumerate(report["panels"]):
                data = draw(key, batch, part, SIZE)
                assert hashlib.sha256(data).hexdigest() == panel["sha256"]
                assert len(panel["counts"]) == 14 and sum(panel["counts"]) == SIZE
                for i, value in enumerate(panel["counts"]):
                    counts[i] += value
                    if i >= 11:
                        assert value == sum(r[1] == i for r in panel["late"])
                if panel["late"]:
                    stream = struct.unpack(f"<{SIZE}Q", data)
                    previous = -1
                    for seed, gate, dug in panel["late"]:
                        assert 11 <= gate <= 13
                        previous = stream.index(seed, previous + 1)
                        if gate == 13:
                            seeds.append(seed)
                            prefixes[str(seed)] = dug
                            if seed in winners:
                                print("winning draw (zero-based)", batch, part, previous, seed)
                                if screener is not None:
                                    run.screener = screener
                                    assert run.screen(data) == panel
                                    print("reproduced screening report for winning shard")
        assert [str(s) for s in seeds] == [r["seed"] for r in report["games"]]
        for game in report["games"]:
            blob = (directory / (game["seed"] + ".jsonl.gz")).read_bytes()
            locks += verify_game(blob, game, prefixes.get(game["seed"]))
            wins += game["status"] == "finish"
            games.append(game)
    assert wins >= 2 or len(batches) == 1024, "incomplete study"
    assert sorted(n for n in names if n.endswith(".jsonl.gz")) == sorted(
        g["seed"] + ".jsonl.gz" for g in games)
    assert len(set(g["seed"] for g in games)) == len(games)
    print("batches", len(paths)-1, "screened", sum(counts), "counts", counts)
    print("unfiltered", Counter(g["status"] for g in games[:BLIND]))
    print("survivors", Counter(g["status"] for g in games[BLIND:]))
    print("verified locks", locks, "runner calls", len(games), "child CPU seconds", round(seconds, 2))
    print("best results", sorted(games, key=lambda g: (-g["cleared"], g["pieces"]))[:3])


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    if len(sys.argv) not in (2, 3):
        raise SystemExit("verify.py STUDY_DIR_OR_ZIP [FLUX_SCREEN]")
    path = Path(sys.argv[1])
    executable = Path(sys.argv[2]) if len(sys.argv) == 3 else None
    if path.is_dir():
        verify(path, executable)
    else:
        with zipfile.ZipFile(path) as archive:
            verify(zipfile.Path(archive), executable)
