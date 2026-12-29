"""Read the one-hidden-hole interface without compiling Rust or loading the search."""

import json
from functools import cache
from pathlib import Path


@cache
def entries():
    with (Path(__file__).parent / "evidence" / "interface").open() as f:
        return {(e, w, s, t): choices for e, w, s, t, choices in map(json.loads, f)}


def best(e, w, s, t, weights):
    """Column weights indexed 0..9. Return value, supported Qs and a prefix representative."""
    if (
        e not in (70, 122, 334, 359, 428)
        or len(w) != 3
        or len(set(w)) != 3
        or not set(w) <= set("JOSZ")
        or s not in range(10)
        or s == 2
        or t not in range(10)
        or s == t
        or len(weights) != 10
        or any(x < 0 for x in weights)
    ):
        raise ValueError("Expected a DDD exit, UVW, S, T and ten nonnegative weights")
    result = (0, [], None)
    for m, j in entries().get((e, w, s, t), ()):
        columns = [x for x in range(10) if x != t and m >> (x - (x > t)) & 1]
        v = sum(weights[x] for x in columns)
        if result[2] is None or v > result[0]:
            result = (v, columns, j)
    return result


if __name__ == "__main__":
    print(best(428, "JZO", 6, 1, [1] * 10))
    print(best(428, "JZO", 6, 1, [int(i in (0, 2, 6, 8)) for i in range(10)]))
