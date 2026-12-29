"""The interface for exactly one remaining hidden column, conditional on an old exit."""

import json
from collections import Counter, defaultdict


from info import before
from model import N, bits, data, details, short, worlds
from worlds import maximal


def masks(y, e):
    combined = defaultdict(int)
    first = {}
    for j, (x, _, path, *_) in enumerate(details):
        if x != e:
            continue
        key = before(path, "legal")
        first.setdefault(key, j)
        combined[key] |= y[j]
    for i in range(0, N, 9):
        rep = {}
        for key, v in combined.items():
            m = (v >> i) & 511
            if m:
                rep.setdefault(m, first[key])
        yield worlds[i][:3], [(m, rep[m]) for m in maximal(rep)], rep


def as_columns(m, t):
    return [i + (i >= t) for i in bits(m)]


def main():
    _, y, _ = data()
    # At the old exit d=3, Q is still hidden exactly for G=3.
    old = {
        e: next(p[:n] for n in range(1, len(p) + 1) if sum(q[1] for q in p[:n]) == 3)
        for e, s, p, *_ in details
    }
    ids = sorted(e for e in old if old[e][-1][3] == 3)
    assert ids == [70, 122, 334, 359, 428] and set(old) == set(short)
    ct = Counter()
    raw = 0
    with open("target/interface", "w") as out:
        for e in ids:
            counts = Counter()
            money = 0
            for (w, s, t), choices, rep in masks(y, e):
                counts[len(choices)] += 1
                raw += len(rep)
                if not choices:
                    continue
                M = [m for m, _ in choices]
                # Every non-maximal option is dominated, and each maximal one
                # is the unique maximum for its own indicator weights.
                assert all(any(m & a == m for a in M) for m in rep)
                assert all(sum((m & a).bit_count() == m.bit_count() for a in M) == 1 for m in M)
                money += max(m.bit_count() for m in M)
                if len(M) == 7:
                    print("maximal seven", e, w, s, t, [as_columns(m, t) for m in M])
                print(json.dumps([e, w, s, t, choices], separators=(",", ":")), file=out)
            ct.update(counts)
            print("exit", e, sorted(counts.items()), "equal value", money)
    print(
        "all",
        sorted(ct.items()),
        "nonzero distinct per block",
        raw,
        "kept",
        sum(k * v for k, v in ct.items()),
    )


if __name__ == "__main__":
    main()
