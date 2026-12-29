"""Compose actual short/long requests on the fixed published board."""

import json
import lzma
from collections import defaultdict
from functools import reduce
from itertools import permutations
from operator import or_

U = "JOSZ"
W = ["".join(w) for w in permutations(U, 2)]
S = [i for i in range(10) if i != 2]
B = [(s, t) for s in S for t in range(10) if t != s]
allw = [(w, s, t) for w in W for s, t in B]
prev = {15, 17, 124, 399, 428, 456, 458, 462, 464}


def groups(path):
    return [(p, d, tuple(v), g, h) for p, d, v, g, h in path]


def join(xs):
    return reduce(or_, xs, 0)


def bits(m):
    while m:
        x = m & -m
        yield x.bit_length() - 1
        m -= x


def maximal(it):
    ans = []
    for m in sorted(set(it), key=lambda m: (-m.bit_count(), m)):
        if not any(m | z == z for z in ans):
            ans.append(m)
    return tuple(ans)


def read():
    with lzma.open("../exit_requests/evidence/six.xz") as f:
        rows = json.load(f)[3]
    p = [groups(z) for z, m in rows]
    assert len(set(tuple(x) for x in p)) == len(set((len(x), x[-1][2:]) for x in p)) == 482
    short = {j: (join(int(m, 16) for m in q[0]) >> 20) & 1023 for j, (z, q) in enumerate(rows)}
    short = {e: m for e, m in short.items() if m}
    pay = defaultdict(int)
    a = defaultdict(int)
    details = []
    for e, m, pat, ww in map(json.loads, open("target/data")):
        assert groups(pat[: len(p[e])]) == p[e] and m & 4 == 0
        a[e] |= m
        r = sum(x[3] == 9 and y < 9 for x, y in zip(pat, [3] + [c[3] for c in pat]))
        assert 0 <= r <= 1
        details.append((e, m, groups(pat), ww, r))
        for i, (all_, same, fast) in enumerate(ww):
            assert fast & ~same == same & ~all_ == 0
            for s in bits(m):
                for k, z in enumerate((all_, same if r else all_, fast)):
                    pay[e, i, s, k] |= z & ~(1 << s)
    assert short == a
    return p, short, pay, details


p, short, pay, details = read()
prefix = [{}, {}, {}]
A = defaultdict(lambda: defaultdict(lambda: defaultdict(set)))
for e in short:
    a, b, c = [z.setdefault(tuple(p[e][: i + 1]), e) for i, z in enumerate(prefix)]
    # The first point with UV,S,T all visible ends the common path.
    # DZ and ZD end it after lock 2, DD after lock 3.
    A[a][b][c if p[e][0][1] and p[e][1][1] else b].add(e)
    code = "".join("D" if d else "Z" if g == 9 else "C" for q, d, v, g, h in p[e])
    assert code in ("DDD", "DDZD", "DZDD", "ZDDD")


def value(e, i, s, k):
    """Bits 0..9 cover long success, 10..19 short. 0..2 mixed, 3 short, 4..6 long only."""
    return (pay[e, i, s, k % 4] if k % 4 < 3 else 0) | (
        (1023 ^ (1 << s)) << 10 if k < 4 and short[e] >> s & 1 else 0
    )
