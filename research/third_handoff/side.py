"""A smallest obstruction for x=z=7. Repair via one public bit of the last old column."""
from collections import Counter
from functools import cache
from itertools import combinations
from game import roots, draws, bits, tensor, np, json

PAIRS = list(combinations(range(10), 2))
TESTS = [(x, a, b) for x in range(10) for a, b in PAIRS if x not in (a, b)]
P = np.array([10*x+a for x, a, b in TESTS])
Q = np.array([10*x+b for x, a, b in TESTS])
MENU = [(0, 5), (1, 7), (4, 6), (8, 9)]
# Last old hole at c>=5 or c<5. Select by x when x=z.
SELECT = ['1001121200', '1300323310']

def score(case, paths):
    # Only positive L histories are needed. Reduce by the observed action or
    # next piece using explicit dictionaries, without assuming contiguous blocks.
    a = tensor([m for h, m in paths])[:, :, [101*x+10*y for x in range(10) for y in range(10)]]
    pay = np.concatenate([a, a[:, :, P]+a[:, :, Q]], axis=2)
    words = [w.ljust(3, '-') for w in draws(case[-2], len(case[1])-2)]
    assert pay.shape == (len(paths), len(words), 460)
    def groups(items, key):
        d = {}
        for i in items:
            d.setdefault(key(i), []).append(i)
        return d.values()
    def solve(rows, d):
        if d == 3:
            return pay[rows].max(axis=0)
        # Before action d the first d letters are known.
        branches = list(groups(range(len(words)), lambda i: words[i][:d]))
        best = []
        for moves in groups(rows, lambda i: str(paths[i][0][d])):
            step = solve(moves, d+1)
            if d == 2:
                indices = range(len(words))
            else:
                indices = [v[0] for v in groups(range(len(words)), lambda i: words[i][:d+1])]
            lookup = {words[i][:d+1]: j for j, i in enumerate(indices)}
            best.append(np.stack([step[sorted({lookup[words[i][:d+1]] for i in v})].sum(axis=0)
                                  for v in branches]))
        return np.maximum.reduce(best)
    values, = solve(list(range(len(paths))), 0)
    assert np.all(values[100:] <= values[P]+values[Q])
    return {TESTS[t]: (int(values[P[t]]), int(values[Q[t]]), int(values[t+100]))
            for t in np.flatnonzero(values[100:] < values[P]+values[Q])}

def data():
    for i, c, s, l, _, _ in roots():
        if l:
            yield i, c, l
    m, result = json.load(open('target/reflected'))
    yield -1, m, result[3]

def check():
    forbid = {}
    keys = {i: d for i, j, a, p, m, d in map(json.loads, open('target/contexts')) if j == 1}
    for i, case, paths in data():
        c = int(case[1][-1])
        f = score(case, paths)
        if i != -1:
            cells = {int(t): int(m, 16) for t, m in keys.get(i, {}).items()}
            assert set(f) == {(x, a, b) for x, a, b in TESTS if
                              not (cells.get(11*x, -1) >> ((1<<a)+(1<<b))) & 1}
        for x in range(10):
            a, b = MENU[int(SELECT[int(c<5)][x])]
            assert x not in (a, b) and (x, a, b) not in f
        if f:
            forbid[i] = c, f
    return forbid

def obstruction(forbid):
    tests = {t for t in TESTS if t[0] == 7}
    who = {t: sorted(i for i, (_, f) in forbid.items() if t in f) for t in tests}
    assert len(tests) == 36 and all(who.values())
    # Roots that uniquely forbid some pair are compulsory. Here they suffice too.
    required = {v[0] for v in who.values() if len(v) == 1}
    assert len(required) == 9 and -1 in required
    print('minimal obstruction at x=z=7', sorted(required))
    for i in sorted(required):
        print('unique', i, [t[1:] for t in sorted(tests) if who[t] == [i]])
    with open('target/obstruction', 'w') as out:
        for t in sorted(tests):
            i = min(required.intersection(who[t]))
            print(*t, i, *forbid[i][1][t], file=out)

@cache
def hits(rows, n):
    if not rows:
        return True
    if not n:
        return False
    return any(hits(tuple(r for r in rows if not (r >> j) & 1), n-1)
               for j in bits(min(rows, key=int.bit_count)))

def menus(forbid):
    # bad[x][c] is the union of forbidden pairs at x=z, last old hole c.
    legal = [sum(1<<j for j, p in enumerate(PAIRS) if x not in p) for x in range(10)]
    bad = [[0]*10 for x in range(10)]
    for c, f in forbid.values():
        for x, a, b in f:
            bad[x][c] |= 1 << PAIRS.index((a, b))
    counts = Counter()
    with open('target/bits', 'w') as out:
        for m in range(512):
            # Complementing the bit changes no family, take bit(9)=0.
            rows = []
            for x in range(10):
                for v in (0, 1):
                    r = legal[x]
                    for c in range(10):
                        if ((m >> c) & 1) == v:
                            r &= ~bad[x][c]
                    rows.append(r)
            n = 0 if 0 in rows else next(d for d in range(1, 21) if hits(tuple(sorted(set(rows))), d))
            counts[n] += 1
            print(m, n, *map(hex, rows), file=out)
            if m == 31:
                print('left/right', n, 'per-key choices', [r.bit_count() for r in rows])
                assert n == 4
    print('minimum distinct pairs per bit (0 = impossible)', sorted(counts.items()))
    assert counts[0] and min(k for k in counts if k) == 4

if __name__ == '__main__':
    f = check()
    obstruction(f)
    menus(f)
