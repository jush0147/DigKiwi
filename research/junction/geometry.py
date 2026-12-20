"""Enumerate all seven-lock geometries reaching the fixed cap, in reverse."""
import json
from functools import cache
from pathlib import Path

PIECES = "IJLOSTZ"
TARGET = 415 | (31 << 10)
FULL = 1023


def translations():
    shapes = json.loads((Path(__file__).resolve().parents[2] / "support/guideline.json").read_bytes())["minos"]
    out = []
    for k, p in enumerate(PIECES):
        cells = shapes[p]["coords"]
        seen = set()
        for r in range(4):
            lo, left = map(min, zip(*cells))
            b = tuple(sorted((y-lo, x-left) for y, x in cells))
            cells = [(-x, y) for y, x in cells]
            if b in seen:
                continue
            seen.add(b)
            if p != "O" and b[1][0] == 0:
                continue
            for x in range(10-max(j for _, j in b)):
                for y in ([0, 1, 2, 3] if p == "O" else [-1]):
                    mask = sum(1 << (10*(i+y)+j+x) for i, j in b if i+y >= 0)
                    hole = "" if p == "O" else str(b[0][1]+x)
                    support = (mask >> 10) & (FULL << (10*(y-1))) if y > 0 else 0
                    out.append((1 << k, p+str(r)+str(x), hole, mask, support))
    assert len(out) == 88 + 36
    return out


FORMS = translations()


def full(m):
    return any((m >> j) & FULL == FULL for j in (0, 10, 20))


def insert(m, y):
    low = (1 << (10*y))-1
    return (m & low) | ((m & ~low) << 10) | (FULL << (10*y))


@cache
def parents(cap, pieces, cleared):
    """Restore the one deleted row exactly once. Discard dead predecessors."""
    if not pieces:
        return ()
    arcs = []
    options = [(cap, cleared)]
    if cleared:
        options += [(insert(cap, y), False) for y in range(3)]
    for expanded, before in options:
        for bit, move, hole, mask, support in FORMS:
            if not pieces & bit or expanded & mask != mask:
                continue
            old = expanded ^ mask
            height = 50 if (pieces ^ bit) & (1 << PIECES.index("O")) else 30
            if old.bit_length() > height or full(old) or (support and not old & support):
                continue
            state = old, pieces ^ bit, before
            if state != (0, 0, False) and not parents(*state):
                continue
            shadow = old | (old >> 10) | (old >> 20) | (old >> 30) | (old >> 40)
            blocked = (shadow & mask) or (hole and (shadow >> int(hole)) & 1)
            arcs.append((state, move, hole, not blocked))
    return tuple(arcs)


def paths(state=(TARGET, 127, True), holes="", moves="", straight=True):
    if not state[1]:
        assert state == (0, 0, False) and len(holes) == 6
        yield holes, moves, straight
    for old, move, h, clear in parents(*state):
        if h and h == (holes or "9")[0]:
            continue
        yield from paths(old, h+holes, move+moves, straight and clear)


if __name__ == "__main__":
    from collections import Counter
    print(Counter(straight for h, m, straight in paths()))
    print(parents.cache_info())
