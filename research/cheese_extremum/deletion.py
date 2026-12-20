"""An unpruned min-plus automaton for the hole-only relaxation.

The three masks record *only* the cells contributed by successful digs.
An edge deletes any subset, pays for holes in those rows, then superposes
one residue. Full rows may stay. The initial state is (0,0,0).
"""
import csv
from functools import lru_cache
from itertools import permutations
from pathlib import Path
import sys
from construct import DIGS

# (anchor offset, low, middle, high), always in bottom-up order.
SHAPES = [(0, 1, 1, 1), (1, 3, 1, 0), (0, 3, 2, 0),
          (0, 3, 1, 0), (1, 7, 0, 0), (1, 3, 2, 0),
          (0, 7, 0, 0), (1, 2, 3, 0), (2, 7, 0, 0), (0, 1, 3, 0)]
EMPTY = (0, 0, 0)


def residues(h):
    return [(a << (h-x), b << (h-x), c << (h-x))
            for x, a, b, c in SHAPES if h >= x and (a|b|c) << (h-x) < 1024]


MOVES = [residues(h) for h in range(10)]


@lru_cache(65536)
def deletes(s):
    """For each retained subsequence, the least top-up cost."""
    d = {}
    for mask in range(8):
        kept, cost = [], 0
        for j, row in enumerate(s):
            if mask >> j & 1:
                cost += 10-row.bit_count()
            else:
                kept.append(row)
        key = tuple(kept + [0]*(3-len(kept)))
        if key not in d or cost < d[key]:
            d[key] = cost
    return tuple(d.items())


def step(front, h):
    before = {}
    for s, d in front.items():
        for t, price in deletes(s):
            v = d+price
            if not (t[0] >> h & 1) and (t not in before or v < before[t]):
                before[t] = v
    result = {}
    for (a,b,c), v in before.items():
        for x,y,z in MOVES[h]:
            if (a & x) or (b & y) or (c & z):
                continue
            key = (a|x, b|y, c|z)
            if key not in result or v < result[key]:
                result[key] = v
    return result


def evaluate(word):
    v = {EMPTY: 0}
    for h in word:
        v = step(v, int(h))
    return v


def normalized(word):
    return {k: 7*len(word)-v for k,v in evaluate(word).items()}


def period(a, b):
    # Compare *all* states and offsets, not a few equal scalar differences.
    v = {EMPTY: 0}
    seen = {}
    for n in range(0, 32, 2):
        cost = min(v.values())
        key = frozenset((k,x-cost) for k,x in v.items())
        if key in seen:
            i, c = seen[key]
            length, gain = n-i, cost-c
            q, r = divmod(100-i, length)
            f100 = min(evaluate((a,b)*((i+r)//2)).values()) + q*gain
            return a,b,i,length,gain,len(v),f100,100+(f100+3)//4
        seen[key] = n, cost
        v = step(step(v,a),b)
    raise AssertionError("period not found")


def verify(directory):
    # Compare all 88 translations to the repository geometry.
    from_rules = [[] for _ in range(10)]
    for _, _, x, h, low, high in DIGS:
        from_rules[h].append(tuple(sum(1 << (x+j) for j, (a,b) in
            enumerate(zip(low,high)) if a <= y < b) for y in range(3)))
    assert all(sorted(a) == sorted(b) for a,b in zip(MOVES, from_rules))

    v0, v1 = normalized("10"), normalized("101")
    assert normalized("010") == normalized("1010") == v0
    assert normalized("0101") == v1
    assert (len(v0), max(v0.values()), len(v1), max(v1.values())) == (21,14,32,15)
    with (directory/"potentials.tsv").open("w") as f:
        print("last", "bottom", "middle", "top", "potential", sep="\t", file=f)
        for h, v in enumerate((v0,v1)):
            for s in sorted(v):
                print(h, *s, v[s], sep="\t", file=f)

    # A maximizing word has a maximizing suffix, since one leading
    # horizontal triple can always be flushed at price 7.
    maxima = list(permutations(range(10),2))
    for n in range(3,6):
        candidates = [(x,)+w for w in maxima for x in range(10) if x != w[0]]
        maxima = [w for w in candidates if min(evaluate(w).values()) == 7*(n-2)]
        left = tuple((n-j-1)%2 for j in range(n))
        assert set(maxima) == {left,tuple(9-x for x in left)}
        print("n", n, "tested", len(candidates), "maximizers", maxima)
    for prefix, cost in [("201",11), ("2101",18)]:
        assert min(v+d for k,v in evaluate(prefix).items()
                   for s,d in deletes(k) if s == EMPTY) == cost
    with (directory/"periods.csv").open("w", newline="") as f:
        rows = csv.writer(f, lineterminator="\n")
        rows.writerow("a b start period gain states F100 locks_lower".split())
        for a,b in permutations(range(10),2):
            rows.writerow(period(a,b))


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
