"""Audit each budget without relying on the independent-set search or subset transform."""

import json
from collections import defaultdict, Counter
import numpy as np
from data import menu, inventory
from verify import second
from loss import weight


def audit():
    base = inventory(77)
    rows = {w: vs for w, j, k, z, vs in menu() if any(a not in base for a, v, m in vs)}
    ids = sorted({a for vs in rows.values() for a, v, m in vs} - base)
    assert len(ids) == 14
    places = {a: 1 << i for i, a in enumerate(ids)}
    checks = defaultdict(list)
    for name, weighted, k, mask, val, price in map(json.loads, open("target/cuts")):
        assert k == mask.bit_count()
        checks[name, weighted].append((k, mask, val, price))
    assert len(checks) == 12
    all_masks = np.arange(16384)
    sizes = np.bitwise_count(all_masks)
    for (name, weighted), trials in checks.items():

        def feature(v):
            if name == "state":
                return v
            if name == "board":
                return v[-1]
            return v[-1][: int(name[6:])]

        records = {w: [(a, feature(v)) for a, v, m in vs] for w, vs in rows.items()}
        lower = np.zeros(len(all_masks), np.int64)
        best = {}
        for k, mask, val, price in trials:
            P = {
                (v[0], v[1], v[2], tuple(v[3])) if name == "state" else tuple(v)
                for v in price
            }
            count = Counter()
            for w, vs in records.items():
                paying = {a for a, f in vs if f in P}
                if paying and not paying & base:
                    count[sum(places[a] for a in paying)] += (
                        weight(w) if weighted else 1
                    )
            result = np.zeros_like(lower)
            for owners, fee in count.items():
                result[(owners & all_masks) == 0] += fee
            assert result[mask] == val
            lower = np.maximum(lower, result)
            best[k] = min((val, mask), best.get(k, (10**9, 0)))
        for k in range(15):
            upper, choice = best[k]
            assert lower[sizes == k].min() == upper
            approved = base | {a for a, b in places.items() if choice & b}
            pairs = {}
            for w, vs in records.items():
                kept = {f for a, f in vs if a in approved}
                deleted = {f for a, f in vs if a not in approved} - kept
                if deleted:
                    pairs[w] = (kept, deleted)
            assert (second(pairs, weighted) if pairs else 0) == upper
        print(
            name,
            int(weighted),
            len(trials),
            [best[k][0] for k in range(15)],
            flush=True,
        )


if __name__ == "__main__":
    audit()
