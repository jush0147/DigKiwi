"""Build public observations and key certificates, checking by cell simulation."""
import json
from pathlib import Path
import sys
from construct import BAG, MINOS, blocks, holes

FULL = 1023
CASES = {
    "best100": ["start12", "cycle30", "cycle30", "finish28"],
    "alternating100": ["strip28"]*3 + ["strip16"],
    "empty10": ["start10"],
    "empty24": ["start12", "finish12"],
    "empty26": ["start12", "finish14"],
    "empty40": ["start12", "finish28"],
    "alternating16": ["strip16"],
    "alternating44": ["strip28", "strip16"],
}


def supply(d):
    return d + max(0, (d-1)//6 - 1)


def encode(obj):
    return json.dumps(obj, separators=(",", ":"))


def shape(p, r):
    w = MINOS[p]["width"]
    cells = MINOS[p]["coords"]
    for _ in range(r):
        cells = [(w-x-1, y) for y, x in cells]
    return cells


def drop(rows, move, use_hold):
    p, r, x = move[0], int(move[1]), int(move[2])
    y0, x0 = MINOS[p]["spawn"]

    def free(y, x, piece):
        return all(0 <= x+j < 10 and y+i >= 0 and
                   (y+i >= len(rows) or not (rows[y+i] >> (x+j)) & 1)
                   for i, j in piece)

    keys = ["Hold"] if use_hold else []
    assert free(y0, x0, shape(p, 0))
    cells = shape(p, r)
    if r:
        keys.append(["", "CW", "Rot180", "CCW"][r])
        assert free(y0, x0, cells)  # the first kick (0,0) works
    dest = x - min(j for i, j in cells)
    while x0 != dest:
        keys.append("Right" if x0 < dest else "Left")
        x0 += 1 if x0 < dest else -1
        assert free(y0, x0, cells)
    while free(y0-1, x0, cells):
        y0 -= 1
    keys.append("HD")
    for i, j in cells:
        assert 0 <= y0+i < 20
        rows[y0+i] |= 1 << (x0+j)
    return keys


def certificates(data, seq):
    stream = "".join(holes(k, data[k]) for k in seq)
    alternating = seq[0].startswith("strip")
    moves = sum((tuple(data[k]) for k in seq), ())
    sizes = [len(data[k]) for k in seq]
    resets = {sum(sizes[:i]) for i in range(1, len(seq))}
    assert all(a != b for a, b in zip(stream, stream[1:]))
    if alternating:
        assert stream == "10"*(len(stream)//2)
    pieces = "".join(m[0] for m in moves)
    if not alternating:
        pieces = pieces[:6]+"O"+pieces[6:]
    partial = pieces[len(pieces)//7*7:]
    pieces += "".join(p for p in BAG+"O" if p not in partial) + BAG+"O"
    assert pieces[:2] not in ("SZ", "ZS")
    bags = [pieces[i:i+7] for i in range(0, len(pieces), 7)]
    assert all(sorted(s) == sorted(BAG+"O") for s in bags)
    yield dict(blocks=seq, holes=stream, bags=bags)
    d = g = 0
    hold = None
    cap = []
    for i, move in enumerate(moves):
        if i in resets:
            assert not cap
        remaining = len(stream)-d
        assert remaining > 0
        if not i:
            g = min(remaining, 9)
        garbage = [FULL ^ (1 << int(h)) for h in stream[d:d+g][::-1]]
        rows = garbage + cap + [0]*(20-g-len(cap))
        j = i+int(bool(hold))
        obs = dict(locked=i, remaining=remaining, garbage_rows=g, rows=rows.copy(),
                   current=pieces[j], hold=hold, next=list(pieces[j+1:j+6]))
        use_hold = not alternating and i == 6
        if use_hold:
            hold = pieces[j]
            assert hold == "O"
        assert pieces[j+int(use_hold)] == move[0]
        keys = drop(rows, move, use_hold)
        dig = int(rows[g-1] == FULL)
        assert rows[:g-dig] == garbage[:g-dig]
        assert dig == (int(move[2]) < 3 if alternating else move[0] != "O")
        n = rows.count(FULL)
        cap = [row for row in rows[g:] if row != FULL]
        while cap and not cap[-1]:
            cap.pop()
        d += dig
        g -= dig
        g = min(len(stream)-d, 9 if n == 0 else g+int(dig and g < 3))
        assert g+len(cap) <= 19
        if not alternating:
            assert len(cap) <= 3 and all(a & b == b for a, b in zip(cap, cap[1:]))
            if dig:
                assert i+1 == supply(d)
        yield dict(observation=obs, inputs=keys, move=move, lines=n, dig=dig,
                   cap_after=cap, garbage_after=g)
    assert d == len(stream)
    if alternating:
        assert len(moves) == d + (7*(d-2)+3)//4
        assert sum(row.bit_count() for row in cap) == 8
    else:
        assert not cap and len(moves) == supply(d)


def write(directory, data):
    directory.mkdir(parents=True, exist_ok=True)
    with (directory/"blocks.txt").open("w") as f:
        for name, moves in data.items():
            print(name, holes(name, moves), " ".join(moves), file=f)
    for name, seq in CASES.items():
        header, *steps = certificates(data, seq)
        with (directory/(name+".jsonl")).open("w") as f:
            for row in [header]+steps:
                print(encode(row), file=f)
        print(name, len(steps), "locks,", sum(len(r["inputs"]) for r in steps),
              "keys, peak cap", max(len(r["cap_after"]) for r in steps))


if __name__ == "__main__":
    write(Path(sys.argv[1]), blocks())
