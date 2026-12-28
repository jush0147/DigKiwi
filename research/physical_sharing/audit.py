"""Check the seal claims by forward motion with raw pivot coordinates.

No shared motion or geometry code. Use the same rules JSON and evidence.
"""
import json
from collections import deque, Counter
from itertools import product
from pathlib import Path

HERE = Path(__file__).resolve().parent
RULES = json.loads((HERE.parents[1] / "support/guideline.json").read_text())["minos"]


def poses(piece):
    m = RULES[piece]
    pts = m["coords"]
    for r in range(4):
        yield pts
        pts = [(m["width"] - 1 - x, y) for y, x in pts]


def kicks(piece, r, k):
    if piece == "O":
        return [(0, 0)]
    if k == 2:
        return [(0, 0), [(1, 0), (0, 1), (-1, 0), (0, -1)][r]]
    return RULES[piece]["kicks"][(">" if k == 1 else "<") + str((r + k) % 4)]


def search(a, hole, piece):
    # Put the top garbage row at -1. Grant every free pose with bottom
    # at least 10. No downward edge can jump more than four rows.
    shapes = list(poses(piece))
    low = [min(y for y, x in pts) for pts in shapes]
    fit, seen, targets = set(), set(), {}
    for r, x, b in product(range(4), range(-3, 10), range(-1, 15)):
        y = b - low[r]
        pts = frozenset((y + j, x + i) for j, i in shapes[r])
        if any(not 0 <= i < 10 or (i != hole if j == -1 else
                                   j < len(a) and a[j] & (1 << i)) for j, i in pts):
            continue
        state = (y, x, r)
        fit.add(state)
        if b >= 10:
            seen.add(state)
        if b == -1:
            targets.setdefault(pts, []).append(state)
    todo = deque(seen)
    while todo:
        y, x, r = todo.popleft()
        moves = [(y - 1, x, r), (y, x - 1, r), (y, x + 1, r)]
        for k in (1, 3, 2):
            t = (r + k) % 4
            for dy, dx in kicks(piece, r, k):
                assert low[r] - dy - low[t] <= 4
                moves.append((y + dy, x + dx, t))
        for state in moves:
            if state in fit and state not in seen:
                seen.add(state)
                todo.append(state)
    return {piece + str(min(s[2] for s in candidates)): bool(seen.intersection(candidates))
            for candidates in targets.values()}


def cost(a, d):
    missing = [format(v, '010b').split('1') for i, v in enumerate(a) if (d >> i) & 1]
    counts = [sum((len(z) + 3) // 4 for z in holes) for holes in missing]
    return max([(sum(len(z) for holes in missing for z in holes) + 3) // 4] + counts)


stats = Counter()
for line in (HERE / "evidence/deletion.jsonl").read_text().splitlines():
    row = json.loads(line)
    if len(row) == 7:
        continue
    game, lock, actual, column, fit, entry, tags, data = row
    a, h = data["a"], data["h"]
    expected = dict(zip(data["forms"], [v != 0 for v in tags], strict=True))
    found = {}
    for piece in RULES:
        found.update(search(a, h, piece))
    assert found == expected, (game, lock, found, expected)
    stats["boards"] += 1
    stats["targets"] += sum(not v for v in found.values())
    if entry > fit:
        stats["all sealed"] += 1
        possible = []
        for d in range(1 << len(a)):
            if cost(a, d) > entry:
                continue
            b = [v for i, v in enumerate(a) if not d >> i & 1]
            if any(any(search(b, h, p).values()) for p in RULES):
                assert cost(a, d) == entry
                possible.append(d)
        assert possible == data["sets"]
assert stats == {"boards": 96, "targets": 101, "all sealed": 15}
print(stats)
