"""A second formulation: one variable per priced feature, no blocker reductions."""

import json
import numpy as np
from data import menu, inventory, WORDS
from loss import weight


def second(pairs, weighted):
    from scipy.optimize import Bounds, LinearConstraint, milp
    from scipy.sparse import coo_matrix

    n = len(pairs)
    price = {
        v: n + i
        for i, v in enumerate(sorted(set().union(*(L for K, L in pairs.values()))))
    }
    ii = []
    jj = []
    vv = []
    upper = []

    def add(ids, values, bound):
        for i, v in zip(ids, values, strict=True):
            ii.append(len(upper))
            jj.append(i)
            vv.append(v)
        upper.append(bound)

    for i, (K, L) in enumerate(pairs.values()):
        add([i] + [price[v] for v in L], [1] + [-1] * len(L), 0)
        for v in K.intersection(price):
            add([i, price[v]], [1, 1], 1)
    matrix = coo_matrix((vv, (ii, jj)), shape=(len(upper), n + len(price))).tocsc()
    c = np.zeros(matrix.shape[1])
    integrality = np.zeros(len(c))
    integrality[:n] = 1
    c[:n] = [-(weight(w) if weighted else 1) for w in pairs]
    r = milp(
        c,
        integrality=integrality,
        bounds=Bounds(0, 1),
        constraints=LinearConstraint(matrix, -np.inf, upper),
        options=dict(mip_rel_gap=0.0),
    )
    assert r.success
    return round(-r.fun)


def check():
    shelf = inventory(77)
    rows = {w: V for w, j, k, z, V in menu() if any(a not in shelf for a, v, m in V)}
    for line in open("target/pricing"):
        name, weighted, active, unresolved, n, v, steps, drop, P, conflicts = (
            json.loads(line)
        )

        def code(t):
            if name == "state":
                return t
            if name == "board":
                return t[-1]
            return t[-1][: int(name[6:])]

        premium = set(
            (q[0], q[1], q[2], tuple(q[3])) if name == "state" else tuple(q) for q in P
        )
        pairs = {}
        for w, V in rows.items():
            kept = {code(t) for a, t, m in V if a in shelf}
            deleted = {code(t) for a, t, m in V if a not in shelf}
            pairs[w] = kept, deleted - kept
        select = [w for w, (K, L) in pairs.items() if not K & premium and L & premium]
        assert (
            len(select) == n and sum(weight(w) if weighted else 1 for w in select) == v
        )
        if name == "state":
            for w in (9635, 11635, 15635, 21635):
                assert pairs[w][1] <= pairs[21365][0]
                assert weight(w) == weight(21365) == 2312
                if not weighted:
                    print(
                        "blocks",
                        w,
                        WORDS[w // 1000],
                        21365,
                        WORDS[21],
                        sorted(pairs[w][1]),
                    )
        assert second(pairs, weighted) == v
        print(name, int(weighted), v, flush=True)


if __name__ == "__main__":
    check()
