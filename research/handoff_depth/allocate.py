"""Build a globally optimal menu for a given integer slot budget."""

from collections import Counter
import json
import lzma
import sys


def make(obj, keep, budget):
    def records(name):
        with lzma.open("evidence/" + name + ".xz") as f:
            yield from map(json.loads, f)

    key = [obj, keep]
    low, front = next(v for g, v in records("frontier") if g == key)
    if budget < low:
        raise ValueError(f"minimum feasible budget is {low}")
    tables = {j: rec[1] for g, j, rec in records("local") if g == key}
    assert len(tables) == 7256
    increments = []
    for j, menu in tables.items():
        delta = [s[0] - r[0] for r, s in zip(menu, menu[1:])]
        assert delta == sorted(delta, reverse=True)
        increments.extend((-value, j, idx) for idx, value in enumerate(delta))
    increments.sort()
    bought = Counter(j for _, j, _ in increments[: budget - low])
    plan = [menu[bought[j]] for j, menu in sorted(tables.items())]
    assert sum(s for s, g in plan) == front[min(budget - low, len(front) - 1)]
    sizes = Counter(len(g) for s, g in plan)
    assert sum(k * n for k, n in sizes.items()) == min(budget, low + len(front) - 1)
    print(
        obj,
        keep,
        budget,
        "score",
        sum(s for s, g in plan),
        "sizes",
        sorted(sizes.items()),
        file=sys.stderr,
    )
    for j, (s, g) in enumerate(plan):
        print(json.dumps([j, g, s], separators=(",", ":")))


if __name__ == "__main__":
    make(*map(int, sys.argv[1:]))
