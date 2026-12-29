"""Exact mass of optimal one/two-board menus under two hole distributions."""

from collections import Counter
from itertools import combinations
from cover import read, matrix, solve, union


def q(x):
    return 1 if x in (0, 9) else 2


def f(x):
    return 16 if x in (0, 9) else 34


def main():
    ratios = Counter()
    per_x = Counter()
    xworst = {}

    # Per-index weights can be summed with bit_count on four disjoint masks.
    def score_shape(dims):
        w = Counter()
        for p in range(7):
            for x in range(10):
                if dims == 1:
                    w[q(x)] |= 1 << (10 * p + x)
                else:
                    for y in range(10):
                        w[f(x) * q(y)] |= 1 << (100 * p + 10 * x + y)
        return list(w.items())

    w1 = score_shape(1)
    w2 = score_shape(2)

    def value(mask, w):
        return sum(m * (mask & v).bit_count() for m, v in w)

    def metrics(pair):
        a, b = pair
        return (b.bit_count(), value(b, w2), a.bit_count() * 9, value(a, w1) * 272)

    def objective(t):
        return t + (t[0] + t[2], t[1] + t[3])

    def best(name, events, k):
        scores = [objective(metrics(m)) for m in set(events)]
        for i, t in enumerate(zip(*scores, strict=True)):
            ratios[name, i] += max(t) * k[i % 2]

    def agg(events):
        return (union(a for a, b in events), union(b for a, b in events))

    for j, a, z, ps, B in read():
        s, t, q0 = map(int, a["garbage"][4:7])
        mult = 7 // len(ps)
        w = mult * f(s) * f(t) * f(q0)
        weights = (mult, w)
        ratios["den", 0] += 81 * 7
        ratios["den", 1] += 7 * f(s) * f(t) * q(q0) * 272**2
        M = matrix(q0, ps, B)
        all_events = list(zip(M["by2"], M["DD"], strict=True))
        best("old", [all_events[z["old"]]], weights)
        best("one", all_events, weights)
        best("any", [agg(all_events)], weights)
        pairs = [(i, k) for i, k in combinations(range(len(B)), 2)]
        best(
            "two",
            [agg([all_events[i], all_events[k]]) for i, k in pairs] or all_events,
            weights,
        )
        d = M["D"]
        u = union(d)
        keep = [all_events[i] for i, z0 in enumerate(d) if z0 == u]
        if not keep:
            keep = [
                agg([all_events[i], all_events[k]])
                for i, k in pairs
                if d[i] | d[k] == u
            ]
        best("best_D_min", keep, weights)
        for p in ps:
            section = [
                (a >> 10 * p & 1023, b >> 100 * p & ((1 << 100) - 1))
                for a, b in all_events
            ]
            best("one_per_P", section, weights)
            best(
                "two_per_P",
                [agg([section[i], section[k]]) for i, k in pairs] or section,
                weights,
            )
            for x in range(10):
                if x == q0:
                    continue
                m = [r["dd"][p][x] for r in B]
                c, packing = solve(m)
                k = len(c)
                per_x[k, bool(union(m))] += 1
                xworst.setdefault(k, (j, p, x, m, c, packing))
                if not union(m):
                    continue
                for budget in (1, 2):
                    if k <= budget:
                        opts = [union(m)]
                    else:
                        opts = m if budget == 1 else [m[i] | m[k] for i, k in pairs]
                    ratios[f"x{budget}", 0] += mult * max(y.bit_count() for y in opts)
                    ratios[f"x{budget}", 1] += (
                        w
                        * f(x)
                        * max(2 * y.bit_count() - (y & 513).bit_count() for y in opts)
                    )
    print("conditional denominators", ratios["den", 0], ratios["den", 1])
    print(
        "DD, by2, total dug with equal and rounded weights. Each column optimized separately."
    )
    for method in (
        "old",
        "one",
        "two",
        "best_D_min",
        "one_per_P",
        "two_per_P",
        "x1",
        "x2",
        "any",
    ):
        line = [ratios[method, i] for i in range(2 if method.startswith("x") else 6)]
        print(
            method,
            line,
            " ".join("%.9f" % (v / ratios["den", i % 2]) for i, v in enumerate(line)),
        )
    print("P,X groups", sorted(per_x.items()))
    print("worst", xworst[max(xworst)])


if __name__ == "__main__":
    main()
