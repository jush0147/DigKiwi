"""Straight nonparticipating preparations, checked against direct simulation."""
import json
from functools import cache

FULL = 1023
N = 12
MINOS = json.load(open("../../support/guideline.json"))["minos"]


def form(p):
    cells = MINOS[p]["coords"]
    seen = set()
    for _ in range(4):
        dy, dx = map(min, zip(*cells))
        v = tuple(sorted((y-dy, x-dx) for y, x in cells))
        if v not in seen:
            yield v
            seen.add(v)
        cells = [(-x, y) for y, x in cells]


shapes = {p: list(form(p)) for p in "IJLOSTZ"}


def clear(b):
    removed = tuple(i for i, r in enumerate(b) if r == FULL)
    return tuple(r for r in b if r != FULL)+(0,)*len(removed), removed


def straight(b, cells):
    return all(not any(r >> x & 1 for r in b[max(y, 0):]) for y, x in cells)


def place(b, cells):
    v = list(b)
    for y, x in cells:
        if y >= 0:
            v[y] |= 1 << x
    return clear(v)


@cache
def digs(b, p, h, direct=True):
    out = []
    for shape in shapes[p]:
        if shape[1][0] == 0:
            continue
        cells = tuple((y-1, x+h-shape[0][1]) for y, x in shape)
        if any(x < 0 or x >= 10 or (y >= 0 and b[y] >> x & 1) for y, x in cells):
            continue
        if direct and not straight(b, cells):
            continue
        out.append((cells, *place(b, cells)))
    return out


@cache
def candidates(b, p, h):
    top = [max((i+1 for i, r in enumerate(b) if r >> x & 1), default=0)
           for x in range(10)]
    assert max(top) <= 6
    out = []
    for shape in shapes[p]:
        for j in range(10-max(x for _, x in shape)):
            offset = max((top[x+j] or -int(x+j == h))-y for y, x in shape)
            if offset < 0:  # D rather than P
                continue
            cells = tuple((y+offset, x+j) for y, x in shape)
            assert straight(b, cells)
            out.append(cells)
    return out


def simulate(b, cells, path):
    v, gone = place(b, cells)
    if gone:
        return False
    for i, (d, _, erased) in enumerate(path):
        if not straight(v, d):
            return False
        v, removed = place(v, d)
        if i+1 < len(path) and removed != erased:
            return False
    return True


def signature(b, path):
    # Rows in the current board mapped back to their identifiers at P.
    rows = list(range(N))
    ceilings = [N]*10
    for i, (cells, after, gone) in enumerate(path):
        for y, x in cells:
            ceilings[x] = min(ceilings[x], rows[max(0, y)])
        if i+1 < len(path):
            rows = [j for r, j in enumerate(rows) if r not in gone]
            b = after
    # Doomed rows stay forbidden, all others get pre-last occupancy.
    last = [FULL]*N
    for j, row in zip(rows, b):
        last[j] = row
    return ceilings, last


def fits(sig, cells):
    ceilings, last = sig
    final = {}
    for y, x in cells:
        if y >= ceilings[x] or last[y] == FULL:
            return False
        final[y] = final.get(y, last[y]) | (1 << x)
    return FULL not in final.values()


def moves(w):
    for p, q in sorted({(w[0], w[1]), (w[1], w[0])}):
        yield p, q+w[2:]


def run(b, w, hs):
    stats = [[0]*4 for _ in hs]
    cert = 0
    witness = []

    def visit(v, cards, depth, spare, path, trace):
        nonlocal cert, witness
        if depth == len(hs):
            return
        h = hs[depth]
        for p, q in moves(cards):
            if spare is None:
                visit(v, q, depth, (v, p, h), [], trace+[("-", p)])
            for opt in digs(v, p, h):
                step = trace+[(h, p, opt[1])]
                item = stats[depth]
                tail = path+[opt]
                if spare is None:
                    item[0] += 1
                    cert = max(cert, depth+1)
                else:
                    item[1] += 1
                    sig = signature(spare[0], tail)
                    for c in candidates(*spare):
                        ok = fits(sig, c)
                        assert simulate(spare[0], c, tail) == ok
                        item[2] += 1
                        item[3] += ok
                        if ok:
                            cert = max(cert, depth+1)
                if len(step) > len(witness):
                    witness = step
                visit(opt[1], q, depth+1, spare, tail, step)
    visit(b, w, 0, None, [], [])
    return cert, stats, witness


def static(b, w, hs, used=False):
    if not hs:
        return True
    for p, q in moves(w):
        if any(static(v, q, hs[1:], used) for _, v, _ in digs(b, p, hs[0], False)):
            return True
        if used:
            continue
        height = max((i+1 for i, r in enumerate(b) if r), default=0)
        for shape in shapes[p]:
            for j in range(10-max(x for _, x in shape)):
                for a in range(height+1):
                    c = [(a+y, x+j) for y, x in shape]
                    if any(b[y] >> x & 1 for y, x in c):
                        continue
                    if all(x == hs[0] if y == 0 else not (b[y-1] >> x & 1) for y, x in c):
                        continue
                    if static(place(b, c)[0], q, hs, True):
                        return True
    return False


def show(b, w, hs):
    print("initial", b, w, hs)
    board = tuple(b)+(0,)*(N-len(b))
    cert, stats, path = run(board, w, hs)
    assert len(path) == len(hs)+1 and cert < len(hs)
    print("projected")
    for entry in path:
        if len(entry) == 2:
            print(*entry)
        else:
            h, p, v = entry
            print(h, p, list(v[:max(i+1 for i, r in enumerate(v) if r)]))
    assert not static(board, w, hs)
    print("no supported solution", cert, stats)
    if w.startswith("OO"):
        for i in range(9):
            m = 3 << i
            t = [(m, m)+(0,)*(N-2)]
            nums = []
            for h, p in zip(hs, "TLJ"):
                t = [v for u in t for _, v, _ in digs(u, p, h, False)]
                nums.append(len(t))
            print("O", i, *nums)
            assert not t


if __name__ == "__main__":
    show([], "OOTLJ", [2, 3, 7])
    show([1017], "ZOTLSIZ", [1, 2, 6, 8, 4])
    with open("target/cert", "w") as out:
        for row, dep in zip(map(json.loads, open("target/states")),
                            map(json.loads, open("target/d2")), strict=True):
            a, k, _, _, (b, w, hs) = row
            d, stats, _ = run(tuple(b)+(0,)*(N-len(b)), w, hs[:5])
            proj = sum(x+y > 0 for x, y, _, _ in stats)
            assert [a, k] == dep[:2] and proj == dep[2][0] and d <= dep[2][2]
            print(json.dumps([a, k, d, stats], separators=(",", ":")), file=out)
