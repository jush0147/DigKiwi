"""Certify a five-world test suite and show why no family of four-world tests suffices."""

import json
from collections import Counter, defaultdict

from cover import minimal, solve
from direct import root, win
from worlds import S, W, allw, bits, join, p, pay, short


def suite():
    # Probe every maximal bad subtable. Passes are monotone in retained exits.
    c = [
        (frozenset(e), sum(1 << allw.index(tuple(q)) for q in rows))
        for e, rows in map(json.loads, open("target/small0"))
    ]
    Q = list(dict.fromkeys(q for es, q in c))
    assert max(m.bit_count() for m in Q) == 5
    root.reset(win[0])
    assert all(root.can(m) for m in Q)
    hit = []
    for es, q in c:
        root.reset({e: 0 if e in es else win[0][e] for e in short})
        fail = sum(1 << i for i, m in enumerate(Q) if not root.can(m))
        assert fail >> Q.index(q) & 1
        hit.append(fail)
    h = minimal(hit)
    ans = solve(h)
    print(
        "clauses",
        len(c),
        "distinct candidates",
        len(Q),
        "nonredundant constraints",
        len(h),
        "best size among these candidates",
        ans[:2],
    )
    pick = ans[2]
    assert all(m & pick for m in hit)
    chosen = [Q[i] for i in bits(pick)]
    print("selected tests by size", sorted(Counter(z.bit_count() for z in chosen).items()))
    # Independent upper check on requirements from exact decision-tree optimality:
    # the conjunction of the selected tests has the same simplified CNF.
    root.reset(win[0])
    req = []
    for m in chosen:
        v, f = root.score(m, True)
        assert v == m.bit_count()
        req.extend(f)
    assert set(minimal(req)) == {sum(1 << e for e in es) for es, _ in c}
    with open("target/suite.json", "w") as f:
        json.dump([[allw[i] for i in bits(m)] for m in chosen], f, separators=(",", ":"))
        print(file=f)


def lower():
    # After the first two digs the only remaining signal is T.
    # Group all matching exits by the third lock, before T is revealed.
    z = defaultdict(list)
    for e in short:
        if p[e][:2] == p[419][:2]:
            z[p[e][2]].append(e)
    assert p[419][0][1] and p[419][1][1] and p[419][1][3] == 3
    assert all(sum(a[1] for a in p[e][:3]) + p[e][2][3] >= 6 for es in z.values() for e in es)
    print("DD 419, third locks", len(z), "positive exits", sum(map(len, z.values())))
    out = []
    for i, w in enumerate(W):
        for s in S:
            for ban in (False, True):
                masks = [
                    join(pay[e, i, s, 0] for e in es if not ban or e != 419) for es in z.values()
                ]
                can_s = any(
                    short[e] >> s & 1 for es in z.values() for e in es if not ban or e != 419
                )
                if not ban:
                    before = masks
                    short_ok = can_s
                else:
                    assert can_s == short_ok
                    for m in range(1, 1024):
                        if m >> s & 1 or m.bit_count() > 4:
                            continue
                        if any(m & x == m for x in before) and not any(m & x == m for x in masks):
                            out.append((w, s, list(bits(m))))
                            assert m.bit_count() == 4
                            for e in (122, 359):
                                assert pay[e, i, s, 0] & m == m
    print("all local losses of size <=4", out)
    assert out == [(w, 1, [3, 5, 7, 9]) for w in ("JO", "JS", "JZ")]
    m = sum(1 << allw.index(("JO", 1, t)) for t in (3, 5, 7, 9)) | 1 << allw.index(("OZ", 9, 3))
    for ban in (False, True):
        root.reset({e: 0 if e == 419 and ban else win[0][e] for e in short})
        print("419 deleted", ban, "best on five", root.score(m)[0])
        assert root.score(m)[0] == 5 - ban
        assert all(root.can(m ^ (1 << j)) for j in bits(m))


if __name__ == "__main__":
    suite()
    lower()
