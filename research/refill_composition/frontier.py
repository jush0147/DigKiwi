"""Pareto counts, the two short-table repairs and every pair affected by refilling."""

import json
from collections import Counter
from itertools import product

from cover import minimal, solve
from direct import ALL, N, original, profile, root, uniform, win
from worlds import S, W, allw, bits, join, p, pay, prev, short


def pareto(it):
    out = []
    for a, b in sorted(set(it), reverse=True):
        if not out or b > out[-1][1]:
            out.append((a, b))
    return out


def frontier(k, keep=short):
    def best(n, q):
        opts = []
        for es in n.open:
            opts.append(
                tuple(
                    (q & join(win[mode][e] for e in es if e in keep)).bit_count() for mode in [3, k]
                )
            )
        for c, parts in n.children:
            pair = [(0, 0)]
            for v in parts:
                if not v & q:
                    continue
                V = best(c, q & v)
                pair = pareto((a + x, b + y) for a, b in pair for x, y in V)
            opts += pair
        return pareto(opts)

    return best(root, ALL)


def pairs(node):
    # For a pair either revealed observations split, or the child must solve jointly.
    out = [0] * N
    for m, _ in node.free:
        for j in bits(m):
            out[j] |= m
    for c, parts in node.children:
        r = pairs(c)
        for x in parts:
            for j in bits(c.any & x):
                out[j] |= r[j] | (c.any & ~x)
    return out


def optima(f):
    if not f:
        yield set()
        return
    n = solve(f)[0]
    forbidden = 0
    for e in bits(f[0]):
        m = 1 << e
        t = minimal(q & ~forbidden for q in f if not q & m)
        forbidden |= m
        if solve(t)[0] == n - 1:
            for a in optima(t):
                yield a | {e}


def which(e):
    # Deterministic uniform long policy. Prefer unextended e428 on ties.
    w, s, t = e
    if s != 5:
        return 428
    return {"OJ": 418, "OS": 443, "OZ": 443, "SO": 418, "ZJ": 418}.get(w, 428)


pair = [("OJ", 0, 1), ("OJ", 7, 4)]


def main():
    for keep in (short, prev, prev | {418, 443}):
        for k in range(3):
            print("Pareto", len(keep), k, frontier(k, keep))
    for k in (0, 1):
        assert uniform(k) == tuple(1 << e for e in (418, 428, 443))
    f = original()
    tables = list(optima(f))
    assert len(tables) == len(set(map(frozenset, tables))) == solve(f)[1]
    print(
        "short-optimal 9 tables, long scores",
        sorted(Counter(profile(0, q) for q in tables).items()),
    )
    print(
        "repair scores for 418,443,both",
        [profile(0, prev | extra) for extra in ({418}, {443}, {418, 443})],
    )
    for k in range(2):
        print("witness policy, mode", k)
        for n, fn in [("A", lambda q: 124), ("B", which)]:
            print(n, [(r, sum(win[r][fn(q)] >> j & 1 for j, q in enumerate(allw))) for r in (3, k)])
        print("cell total", sum(m.bit_count() for m in win[k].values()))
    print("e124 second returns", [allw[i] for i in bits(win[0][124] & ~win[1][124])])
    for w in W:
        for s in S:
            ix = W.index(w)
            r = [list(bits(pay[e, ix, s, 0])) for e in (418, 428, 443)]
            if max(map(len, r)) > len(r[1]):
                print("gain", w, s, r)
    print("clairvoyant", [join(w.values()).bit_count() for w in win])
    root.reset(win[0])
    a = pairs(root)
    root.reset(win[1])
    b = pairs(root)
    assert all(not y & ~x for x, y in zip(a, b))
    z = [(i, j) for i in range(N) for j in bits(a[i] & ~b[i]) if i < j]
    print(
        "winner pairs",
        [(sum(v.bit_count() for v in x) - sum(bool(v) for v in x)) // 2 for x in (a, b)],
    )
    print("pairs gained", len(z), "same letters", sum(allw[i][0] == allw[j][0] for i, j in z))
    with open("target/pairs", "w") as f:
        for i, j in z:
            assert not root.can(1 << i | 1 << j)
            print(json.dumps([allw[i], allw[j]], separators=(",", ":")), file=f)
    root.reset(win[0])
    assert all(root.can(1 << i | 1 << j) for i, j in z)
    assert tuple(map(allw.index, pair)) in z
    for k in (0, 1):
        Q = [{e for e in short if win[k][e] >> allw.index(a) & 1} for a in pair]

        # S differs, so having a common prefix up to S is necessary and sufficient.
        def pre(e):
            return tuple(p[e][: 2 if p[e][0][1] else 1])

        print(
            "OJ 01 vs 74",
            k,
            list(map(len, Q)),
            "common plans",
            [(a, b) for a, b in product(*map(sorted, Q)) if pre(a) == pre(b)],
        )


if __name__ == "__main__":
    main()
