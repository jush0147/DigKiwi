"""One-lock delay ablation using only published route supports from #412."""
from collections import defaultdict, Counter
from fractions import Fraction
import json
import lzma
import sys

from values import masks, split

NAMES = ('full', 'U', 'AU', 'BU', 'holes', 'none')

def data(name):
    with lzma.open('evidence/' + name + '.xz', 'rt') as source:
        yield from map(json.loads, source)

def signals(g, xy, u):
    # A and B name the first and second *new* holes in the target.
    a, b = divmod(xy, 10) if g == 3 else (xy % 10, None)
    return ((xy, u), u, (a, u), (b, u), xy, ())

def blocks(g, ws, us):
    groups = [defaultdict(int) for _ in NAMES]
    for j, xy in enumerate(ws):
        for i, u in enumerate(us):
            for col, value in zip(groups, signals(g, xy, u)):
                col[value] |= 1 << (j * len(us) + i)
    return [tuple(col.values()) for col in groups]

def slow(z, us, g, j):
    # Cross-check without any packed worlds. Every (world, path) counts once.
    wins = defaultdict(set)
    for route, at, table in z[-1]:
        seq = tuple((piece, tuple(board)) for piece, board in route[:j])
        for xy, mask in table:
            for i, u in enumerate(us):
                if mask >> i & 1:
                    wins[xy, u].add(seq)
    freq = [defaultdict(Counter) for _ in NAMES]
    for (xy, u), seqs in wins.items():
        for col, value in zip(freq, signals(g, xy, u)):
            col[value].update(seqs)
    return [sum(max(x.values()) for x in col.values()) for col in freq]

def compute():
    for profile, (a, k, ws, us, mat), (a2, k2, us2, roots, cost) in zip(
            data('profiles'), data('matrix'), data('routes'), strict=True):
        g = profile['g']
        assert (a, k, us) == (a2, k2, us2)
        assert (a, k) == (profile['a'], profile['k'])
        assert len(ws) == 9**(5-g)
        groups = blocks(g, ws, us)
        table = []
        for z, ref in zip(roots, mat, strict=True):
            full, *_, prefix, seam, raw = masks(z, len(us), ws, g)
            assert full == int(ref[0], 16)
            prev = [full.bit_count()] * len(groups)
            steps = []
            for j in range(1, g+1):
                row = ([split(prefix[j].values(), col) for col in groups]
                       if full else [0] * len(groups))
                assert row == slow(z, us, g, j)
                v, u, au, bu, h, none = row
                assert v == full.bit_count() and h == ref[6][j]
                assert v >= max(au, bu, h) and min(au, bu) >= u >= none
                assert h >= none and u >= ref[7][0] and none >= ref[7][2]
                assert g == 3 or (au == v and bu == u)
                assert all(l <= r for l, r in zip(row, prev))
                steps.append(row)
                prev = row
            table.append(steps)
        for j in range(g):
            rows = [item[j] for item in table]
            opt = list(map(max, zip(*rows)))
            hist = rows[profile['histid']]
            assert opt[0] == profile['V'] and hist[0] == profile['hist']
            yield [a, k, g, j+1, profile['t'], opt, hist, rows]

def report(records):
    print('g j mode n', *NAMES, 'loss_counts_in_same_order')
    for g in (0, 3, 4):
        for j in range(1, (g or 3)+1):
            sub = [r for r in records if (not g or r[2]==g) and r[3]==j]
            for label, rows in (
                    ('opt', [r[5] for r in sub]), ('hist', [r[6] for r in sub]),
                    ('all_z', [row for r in sub for row in r[7]])):
                print(g, j, label, len(rows), *map(sum, zip(*rows)),
                      *(sum(v < row[0] for row, v in zip(rows, col)) for col in zip(*rows)))
            if g == 0:
                print('equal_root', *('%.8f' % (sum(Fraction(r[5][i], r[4]) for r in sub)/len(sub))
                                      for i in range(len(NAMES))))
    print('game lock g j total opt hist')
    for a,k,g,j,t,opt,hist,_ in records:
        if j==1 and (min(opt)<opt[0] or min(hist)<hist[0]):
            print(a,k,g,j,t,*opt,*hist)

if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    rows = list(compute())
    assert len(rows) == 3*123 + 4*159
    if len(sys.argv) == 2:
        with open(sys.argv[1], 'w') as f:
            for row in rows:
                print(json.dumps(row,separators=(',',':')),file=f)
    report(rows)
