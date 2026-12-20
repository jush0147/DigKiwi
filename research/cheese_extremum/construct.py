"""Find small composable blocks. Only straight drops and gapless skylines.

Token pRx = kind, clockwise quarter turns, leftmost occupied column.
h is the garbage column, or -1 for a setup. Positions are zero-based.
"""
from functools import cache
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
MINOS = json.loads((HERE / "../../support/guideline.json").read_text())["minos"]
BAG = "ISZTLJ"


def shapes():
    """A shape has consecutive cells in each column. Keep just its floor and height."""
    for p, spec in MINOS.items():
        cells = spec["coords"]
        seen = set()
        for r in range(4):
            bottom, left = map(min, zip(*cells))
            b = tuple(sorted((x-left, y-bottom) for y, x in cells))
            cells = [(-x, y) for y, x in cells]
            if b in seen:
                continue
            seen.add(b)
            cols = [sorted(y for x, y in b if x == i) for i in range(b[-1][0]+1)]
            for c in cols:
                assert c == list(range(c[0], c[-1]+1))
            yield p, r, tuple(c[0] for c in cols), tuple(map(len, cols))


def digs():
    for p, r, bottom, heights in shapes():
        if bottom.count(0) != 1:
            continue
        index = bottom.index(0)
        floor = tuple(max(0, v-1) for v in bottom)
        top = tuple(a+b-1 for a, b in zip(bottom, heights))
        for x in range(11-len(top)):
            yield p, r, x, x+index, floor, top


# The order is for finding short witnesses, not for counting solutions.
ORDER = "I1 S1 Z1 T2 T1 T3 L2 L3 J2 J1".split()
DIGS = sorted(digs(), key=lambda m: (ORDER.index(m[0]+str(m[1])), m[2]))
assert len(DIGS) == 88


def empty_block(length, skip_o=False, previous=7, opening=""):
    """Six digs per bag, then O (the first O goes to Hold when skip_o)."""
    height = (0,)*10

    @cache
    def solve(i, rest, cap, last):
        if i == length:
            return () if cap == height else None
        if not rest:
            if skip_o and i == 6:
                return solve(i, BAG, cap, last)
            for x in range(9):
                if cap[x] != cap[x+1] or cap[x] > 1:
                    continue
                hi = cap[x]+2
                new = cap[:x]+(hi, hi)+cap[x+2:]
                cut = min(new)
                child = solve(i+1, BAG, tuple(v-cut for v in new), last)
                if child is not None:
                    return (f"O0{x}",)+child
            return None
        for p, r, x, h, floor, top in DIGS:
            if p not in rest or last == h or (i < len(opening) and p != opening[i]):
                continue
            end = x+len(top)
            if cap[x:end] != floor:
                continue
            new = cap[:x]+top+cap[end:]
            cut = min(new)
            child = solve(i+1, rest.replace(p, ""), tuple(v-cut for v in new), h)
            if child is not None:
                return (f"{p}{r}{x}",)+child
        return None

    result = solve(0, BAG, height, previous)
    assert result
    solve.cache_clear()
    return result


# Each pair fills the left three columns of two ordinary lines.
# Z on hole 1 first, then vertical J on 0. Their overhangs interlock.
PAIRS = {"A": ("T20", "L20"), "B": ("Z11", "J10")}
RIGHT = [(p, r, x, base, delta) for p, r, base, delta in shapes()
         for x in range(8-len(base))]


def strip(schedule, rows):
    """Tile columns 3..9 in bag order, in coordinates before row deletion."""
    needed = [0]
    for _, pairs in schedule:
        needed.append(min(rows, needed[-1]+2*len(pairs)))

    @cache
    def step(i, rest, heights):
        if not rest:
            if min(heights) < needed[i]:
                return None
            if i == len(schedule):
                return ()
            return step(i+1, schedule[i][0], heights)
        options = []
        for p, r, x, floor, add in RIGHT:
            if p not in rest:
                continue
            y = heights[x]-floor[0]
            if any(heights[x+j] != y+c for j, c in enumerate(floor)):
                continue
            new = list(heights)
            for j, v in enumerate(add):
                new[x+j] += v
            if max(new) > rows+2 or max(new)-min(new) > 4:
                continue
            options.append((sum(v*v for v in new), p, r, x, tuple(new)))
        for _, p, r, x, new in sorted(options):
            child = step(i, rest.replace(p, ""), new)
            if child is not None:
                return ((i, f"{p}{r}{x+3}"),)+child
        return None

    tiles = step(0, "", (0,)*7)
    assert tiles
    steps = []
    for i, (_, pairs) in enumerate(schedule, 1):
        steps.extend(m for j, m in tiles if j == i)
        for name in pairs:
            steps.extend(PAIRS[name])
    step.cache_clear()
    return tuple(steps)


def blocks():
    a, b, c = ("IOSZJ", "A"), ("IOSTL", "B"), ("IOS", "AB")
    return {
        "start12": empty_block(13, True, 10, "STZL"),
        "cycle30": empty_block(35),
        "finish28": empty_block(32),
        "start10": empty_block(10, True, 10),
        "finish12": empty_block(13),
        "finish14": empty_block(16),
        "strip28": strip([a, b]*2 + [c, a, b]*2 + [c], 28),
        "strip16": strip([a, b]*2 + [c, ("IO", "AB")], 14),
    }


def hole(move):
    if move[0] == "O":
        return ""
    p, r, x = move
    return str(next(h for a, b, c, h, _, _ in DIGS if (a, b, c) == (p, int(r), int(x))))


def holes(name, moves):
    return "".join(hole(m) for m in moves if not name.startswith("strip") or int(m[2]) < 3)


if __name__ == "__main__":
    for k, v in blocks().items():
        print(k, holes(k, v), " ".join(v), flush=True)
