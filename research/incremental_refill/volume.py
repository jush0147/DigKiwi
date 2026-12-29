"""Minimum additive dispatch cost, including certificates with more exits."""

import json
from math import prod

from factors import Z, compile_all, priced
from model import bits, data, short
from online import idx


def minimum(a, cost, goal, live):
    fixed = a.cost(goal)

    def total(m):
        return sum(cost[e] for e in bits(m))

    best = total(live & a.mask)
    solutions = []
    calls = 0
    order = sorted(
        (e for e in bits(a.mask ^ fixed) if cost[e]), key=lambda e: (cost[e], e)
    )

    def visit(chosen, left):
        nonlocal best, solutions, calls
        calls += 1
        used = total(chosen)
        if used > best:
            return
        if a.val(chosen) <= goal:
            if used < best:
                best = used
                solutions = []
            solutions.append(chosen)
            return
        left &= Z(e for e in order if cost[e] <= best - used)
        if a.val(chosen | left) > goal:
            return
        # Find a large infeasible superset, then branch on its complement.
        pool = chosen
        for e in order:
            if (left >> e) & 1 and a.val(pool | 1 << e) > goal:
                pool |= 1 << e
        clause = left & ~pool
        assert clause
        for e in order:
            if clause >> e & 1:
                left ^= 1 << e
                visit(chosen | 1 << e, left)

    visit(fixed, a.mask ^ fixed)
    assert solutions and len(set(solutions)) == len(solutions)
    if best:
        print(
            "first",
            a.id,
            "forced",
            total(fixed),
            "optimal",
            best,
            "calls",
            calls,
            "add",
            [list(bits(m ^ fixed)) for m in solutions],
        )
    return solutions


def main():
    old, y, _ = data()
    a = compile_all(old, y)
    goal = priced(a, Z(short))
    q = [int(s.split()[7]) for s in open("target/on") if s[0].isdigit()]
    solo = dict(map(json.loads, open("target/solo")))
    assert len(solo) == len(short) and set(solo) == set(short)
    assert [solo[e] for e in q] == list(map(json.loads, open("target/online-log")))
    for key in ("roots", "bfs"):
        print(key)
        cost = {e: s[key] for e, s in solo.items()}
        zero = {e for e, v in cost.items() if v == 0}
        if key == "bfs":
            assert zero == {e for e in short if not any(old[j] for j in idx[e])}
        else:
            assert not zero
        print("free exits omitted", len(zero))
        assert all(solo[e]["roots"] == len(idx[e]) for e in short)
        choices = [minimum(f, cost, goal, Z(q)) for f in a]
        chosen = sum(c[0] for c in choices)
        assert priced(a, chosen) == goal == priced(a, chosen, False)
        lo = sum(cost[e] for e in bits(chosen))
        print(
            "total",
            sum(cost.values()),
            "live",
            sum(cost[e] for e in q),
            "optimal",
            lo,
            "ways",
            prod(map(len, choices)),
            "exits",
            list(bits(chosen)),
        )


if __name__ == "__main__":
    main()
