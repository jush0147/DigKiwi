"""Finite min-max via separation over the 14 optional histories."""

import numpy as np
from conflict import solve
from loss import weight
from data import inventory
import json


def zeta(cost, bits):
    for k in range(bits):
        block = cost.reshape(-1, 2, 1 << k)
        block[:, 1] += block[:, 0]
    return cost[::-1]


def robust(rows, optional, key, weighted, prefix, out):
    bit = {a: 1 << k for k, a in enumerate(optional)}
    coded = {w: [(bit.get(a, 0), v) for a, v, m in V] for w, V in rows.items()}

    def score(P):
        premium = set(P)
        values = np.zeros(1 << len(bit), np.int64)
        for w, V in coded.items():
            mask = 0
            for b, v in V:
                if key(v) in premium:
                    if not b:
                        mask = 0
                        break
                    mask |= b
            if mask:
                values[mask] += weight(w) if weighted else 1
        return zeta(values, len(bit))

    low = np.zeros(1 << len(bit), np.int64)
    result = []
    calls = 0
    N = np.bitwise_count(np.arange(len(low)))
    for k in range(len(bit) + 1):
        subset = np.flatnonzero(N == k)
        best = 10**10
        while True:
            mask = int(subset[low[subset].argmin()])
            if low[mask] >= best:
                break
            touched = {
                w: [(not b or (mask & b) != 0, v) for b, v in V]
                for w, V in coded.items()
                if any(b and not mask & b for b, v in V)
            }
            r = solve(touched, key, weighted)
            calls += 1
            prices = score(r[6])
            assert prices[mask] == r[3]
            low = np.maximum(low, prices)
            print(
                json.dumps(
                    [prefix, weighted, k, mask, r[3], r[6]], separators=(",", ":")
                ),
                file=out,
            )
            if prices[mask] < best:
                best = int(prices[mask])
                at = mask
        result.append((best, [a for a in optional if bit[a] & at]))
    print(prefix, int(weighted), calls, [v for v, s in result], result[1:3], flush=True)


def main():
    shelf = inventory(77)
    rows = load_raw(shelf)
    ids = sorted({a for V in rows.values() for a, v, m in V} - shelf)
    assert len(ids) == 14
    print("optional", ids, flush=True)
    with open("target/cuts", "w") as out:
        for prefix, key in [
            ("state", lambda v: v),
            ("board", lambda v: v[-1]),
            ("bottom4", lambda v: v[-1][:4]),
            ("bottom3", lambda v: v[-1][:3]),
            ("bottom2", lambda v: v[-1][:2]),
            ("bottom1", lambda v: v[-1][:1]),
        ]:
            for w in (False, True):
                robust(rows, ids, key, w, prefix, out)


def load_raw(shelf):
    from data import menu

    return {w: V for w, j, k, z, V in menu() if any(a not in shelf for a, v, m in V)}


if __name__ == "__main__":
    main()
