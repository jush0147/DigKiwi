"""Independently check the complete action traces, outside the scoring loop."""
from collections import Counter
import gzip
import json
from pathlib import Path
import struct
import sys
import zipfile

# Reuse only the original independent Python geometry and supply checks.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "flux"))
from verify import COLORS, FULL, RULES, cells, upper
from run import BLIND, SIZE, WORKERS, draw


def check_disjoint(seeds):
    """Compare 64-bit IDs against Flux's entire released draw and the pilot."""
    assert len(seeds) == 300
    assert seeds.isdisjoint(range(810000,810064))
    prior = Path(__file__).resolve().parents[1] / "flux/evidence/draw.json"
    key = json.loads(prior.read_text())["key"]
    assert seeds.isdisjoint(struct.unpack(f"<{BLIND}Q", draw(key,-1,0,BLIND)))
    for batch in range(1024):
        for part in range(WORKERS):
            ids = struct.unpack(f"<{SIZE}Q", draw(key, batch, part, SIZE))
            assert seeds.isdisjoint(ids)
    print("No repeated IDs against the pilot or", BLIND+1024*SIZE*WORKERS, "Flux seeds")



def spawn(board, kind):
    y, x = RULES[kind]["spawn"]
    shape = cells(kind, 0)
    if any(y+i == 19 and board[19] >> (x+j) & 1 for i,j in shape):
        y += 1
    blocked = any(y+i == 20 and board[20] >> (x+j) & 1 for i,j in shape)
    return y, x, blocked


def lock(board, kind, commands, selected):
    """Execute the keys. The requested placement is a prediction, never an input."""
    y, x, blocked = spawn(board, kind)
    assert not blocked
    rotation = 0
    ignored = 0

    def valid(y, x, r):
        # The simulator checks the deadline at spawn and includes it in
        # line clears, but ordinary movement collides only with rows 0..19.
        return all(0 <= x+j < 10 and y+i >= 0 and
                   (y+i >= 20 or not (board[y+i] >> (x+j) & 1))
                   for i,j in cells(kind, r))

    assert valid(y, x, rotation)
    for cmd in commands + ["HD"]:
        if cmd in ("SD", "HD"):
            while valid(y-1, x, rotation):
                y -= 1
            continue
        if cmd in ("Left", "Right"):
            new = rotation
            tests = [(0, 1 if cmd == "Right" else -1)]
        else:
            new = (rotation + {"CW": 1, "CCW": -1, "Rot180": 2}[cmd]) % 4
            if cmd == "Rot180":
                tests = [(0, 0)]
                if kind != "O":
                    tests.append([(1, 0), (0, 1), (-1, 0), (0, -1)][rotation])
            else:
                key = (">" if cmd == "CW" else "<") + str(new)
                tests = RULES[kind]["kicks"].get(key, [(0, 0)])
        for dy, dx in tests:
            if valid(y+dy, x+dx, new):
                y, x, rotation = y+dy, x+dx, new
                break
        else:
            ignored += 1
    actual = {(y+i, x+j) for i,j in cells(kind, rotation)}
    color, bottom, left, rot, _, _ = selected
    assert kind == color
    shape = cells(kind, rot)
    y0, x0 = map(min, zip(*shape))
    target = {(bottom+i-y0, left+j-x0) for i,j in shape}
    for i,j in actual:
        if i <= 20:
            board[i] |= 1 << j
    return all(i >= 20 for i,j in actual), ignored, actual != target


def inspect(lines):
    *rows, final = map(json.loads, lines)
    board, g, remaining, new = [0]*21, 0, 100, 9
    known, hold, bag, draws = [], None, 127, 0
    stop = None
    deviations = []
    topout = False
    for t, rec in enumerate(rows):
        assert not topout
        assert rec["turn"] == t and rec["remaining"] == remaining
        assert rec["hold"] == hold
        visible = [rec["cur"], *rec["q"]]
        assert len(visible) == 6 and visible[:len(known)] == known
        if not t:
            assert set(visible[:2]) != {"S", "Z"}
        for c in visible[len(known):]:
            bit = 1 << COLORS.index(c)
            assert bag & bit
            bag = (bag ^ bit) or 127
            draws += 1
        assert draws == rec["draws"] and bag == rec["mask"]
        board = (rec["rows"][:new] + board)[:21]
        assert len(rec["deadline"]) == 10
        assert board[20] == sum(1 << j for j,c in enumerate(rec["deadline"]) if c != " ")
        assert not spawn(board, visible[0])[2]
        g += new
        assert board[:20] == rec["rows"] and g == rec["g"]
        assert rec["spawned"] == 100 - remaining + g
        assert 1 <= g <= min(remaining, 9)
        assert all(r.bit_count() == 9 for r in board[:g])
        assert all(board[i] != board[i-1] for i in range(1, g))
        assert rec["non_o_upper"] == upper(161-t, hold, visible, bag)
        cmd = rec["path"][1:-1].split(", ") if rec["path"] != "[]" else []
        assert rec["inputs"] == 1+len(cmd)
        swap = cmd[:1] == ["Hold"]
        assert rec["selected"][4] == swap
        piece, *known = visible
        if swap:
            hold, piece = piece, hold or known.pop(0)
            cmd.pop(0)
        assert "Hold" not in cmd
        if stop is None and rec["non_o_upper"] < remaining:
            stop = t
        out, ignored, mismatch = lock(board, piece, cmd, rec["selected"])
        if ignored or mismatch:
            deviations.append(dict(lock=t+1, bound=stop, ignored=ignored, mismatch=mismatch))
        digs, count = board[:g].count(FULL), board.count(FULL)
        assert digs <= 1
        board = [r for r in board if r != FULL] + [0]*count
        remaining -= digs
        g -= digs
        new = min(remaining-g, 9-g if not count else int(digs and g < 3))
        # Incoming garbage cannot affect the next spawn except by lifting
        # the top rows. At least three visible old rows suffice in this data.
        topout = out or spawn(([0]*new + board)[:21], known[0])[2]
    assert topout == (final["status"] == "topout")
    assert final["pieces"] == len(rows) <= 161 and final["cleared"] == 100-remaining
    assert (remaining == 0) == (final["status"] == "finish")
    assert final["status"] in ("finish", "topout", "unknown") or (
        final["status"] == "limit" and len(rows) == 161)
    if deviations:
        print(final["arm"], final["seed"], deviations)
        assert all(d["bound"] is not None and d["lock"] > d["bound"] for d in deviations)
    return len(rows), final["arm"]


def check(directory):
    locks, games = Counter(), Counter()
    seeds = Counter()
    for file in sorted(directory.iterdir(), key=lambda p: p.name):
        if not file.name.startswith("blind-") or not file.name.endswith(".jsonl.gz"):
            continue
        try:
            lines = gzip.decompress(file.read_bytes()).splitlines()
            n, arm = inspect(lines)
            seeds[int(json.loads(lines[-1])["seed"])] += 1
        except Exception:
            print("Failed", file.name)
            raise
        locks[arm] += n
        games[arm] += 1
    print("verified games", games, "locks", locks, "total", sum(locks.values()))
    assert games == Counter({"flux": 300, "kite": 300, "tilt": 300})
    assert set(seeds.values()) == {3}
    check_disjoint(set(seeds))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    root = Path(sys.argv[1])
    if root.is_dir():
        check(root)
    else:
        with zipfile.ZipFile(root) as z:
            check(zipfile.Path(z))
