"""An exact monotone CNF for retaining every short/long objective on this example."""

import json
from collections import Counter, defaultdict
from functools import cache

from boxes import local, private, subset, within
from worlds import A, B, S, bits, join, p, short, value


def minimal(xs):
    ans = []
    for m in sorted(set(xs), key=lambda m: (m.bit_count(), m)):
        if not any(subset(z, m) for z in ans):
            ans.append(m)
    return tuple(ans)


def either(terms):
    # Disjunction of monotone CNFs. () represents True and (0,) False.
    f = (0,)
    for t in terms:
        f = minimal(x | y for x in f for y in t)
    return f


def flatten(*terms):
    return minimal(q for term in terms for q in term)


def atom(es, i, s, k, z):
    return sum(1 << e for e in es if value(e, i, s, k) >> z & 1)


def coord(cs, u, k, j, m):
    i, s = 3 * u + j // 9, S[j % 9]
    return either(minimal(atom(es, i, s, k, z) for z in bits(m)) for es in cs.values())


def second(bs, u, k, x):
    # S and T observed at lock 1. The lock 2 decision is shared across V.
    for s, t in B:
        yield either(
            minimal(
                atom(set.union(*cs.values()), 3 * u + v, s, k, z)
                for v in range(3)
                for z in (t, t + 10)
                if x[v * 9 + S.index(s)][0] >> z & 1
            )
            for cs in bs.values()
        )


def main(k, save=False):
    L = {(a, u): local(bs, u, k, short.keys()) for a, bs in A.items() for u in range(4)}
    # Candidate active first locks: the remaining locks are covered by one of these.
    excl = defaultdict(dict)
    for a, u in L:
        for x in L[a, u].values():
            w = private(x, [y for r in A if r != a for y in L[r, u].values()])
            if w is not None:
                excl[a][u] = w
                break

    def dominates(r, a):
        return all(
            all(any(within(x, y) for y in L[r, u].values()) for x in L[a, u].values())
            for u in range(4)
        )

    redundant = {a: next((r for r in excl if dominates(r, a)), None) for a in A if a not in excl}
    print("mode", k, "exclusive U", [(a, list(q)) for a, q in excl.items()], "dominated", redundant)
    assert all(redundant.values()) and all(len(v) >= 2 for v in excl.values())
    tests = {}

    def record(a, u, w, cnf):
        assert 0 not in cnf
        if not cnf:
            return
        v = next(v for v in excl[a] if v != u)
        for f in cnf:
            tests.setdefault(f, (a, u, w, v, excl[a][v]))

    for a in excl:
        for u in range(4):
            d = L[a, u]
            bs = A[a]
            if not p[a][0][1]:
                x = d[a]
                record(a, u, tuple(z[0] for z in x), flatten(*second(bs, u, k, x)))
                continue
            for x in dict.fromkeys(d.values()):
                rivals = [y for y in d.values() if x != y]
                if any(within(x, y) for y in rivals):
                    continue
                eq = [b for b in d if d[b] == x]
                if len(eq) > 1:
                    assert max(map(len, x)) == 1
                    w = private(x, rivals)
                    assert w
                    record(
                        a,
                        u,
                        w,
                        either(
                            flatten(*(coord(bs[b], u, k, j, m) for j, m in enumerate(w)))
                            for b in eq
                        ),
                    )
                    continue
                for j, X in enumerate(x):
                    for m in X:
                        f = coord(bs[eq[0]], u, k, j, m)
                        if not f:
                            continue
                        w = private(x[:j] + ((m,),) + x[j + 1 :], rivals)
                        assert w, (a, u, eq, j, m)
                        record(a, u, w, f)
    F = minimal(tests)
    print("clauses", len(tests), "irredundant", len(F), Counter(q.bit_count() for q in F))
    print(
        "active exits",
        join(F).bit_count(),
        "forced",
        list(bits(join(m for m in F if m.bit_count() == 1))),
    )
    sol = solve(F)
    print(
        "min",
        sol[0],
        "ways",
        sol[1],
        "one",
        list(bits(sol[2])),
        "mandatory at min",
        list(bits(sol[3])),
    )
    if k == 0:
        # The fast checker needs only this list.
        with open("target/requirements.json", "w") as f:
            print(json.dumps([list(bits(q)) for q in F], separators=(",", ":")), file=f)
    if save:
        with open("target/cert" + str(k), "w") as f:
            for q in F:
                print(json.dumps([list(bits(q)), *tests[q]], separators=(",", ":")), file=f)
    return F


@cache
def solve(F):
    # Partition by the earliest hit in the smallest clause. Disjoint, counts ties.
    if not F:
        return (0, 1, 0, 0)
    if not F[0]:
        return (1000, 0, 0, 0)
    cost, n, rep, common = 1000, 0, 0, 0
    forbidden = 0
    for e in bits(F[0]):
        m = 1 << e
        v, c, s, r = solve(minimal(q & ~forbidden for q in F if not q & m))
        forbidden |= m
        if v + 1 < cost:
            cost, n, rep, common = v + 1, c, s | m, r | m
        elif v + 1 == cost:
            n += c
            common &= r | m
    return cost, n, rep, common


if __name__ == "__main__":
    for k in range(7):
        main(k, True)
