"""Check the partial table certificates against the previous, unmodified Python tree."""

import json
import sys
from collections import Counter, defaultdict
from functools import cache
from pathlib import Path

sys.path.insert(0, "../incremental_refill")
from model import details, data, join, bits, tree, short, S, score
from rounded import frontier, choose, mass

old, truth, times = data()


def read(name):
    with open("target/" + name) as src:
        yield from map(json.loads, src)


@cache
def dense(s, mask):
    v = 0
    for b in bits(mask):
        t, q = divmod(b, 10)
        assert t < 10 and t != s and t != q
        v |= 1 << (9 * (t - (t > s)) + q - (q > t))
    return v


def unpack(w, s, mask):
    return dense(s, mask) << (729 * w + 81 * S.index(s))


def sizes(a):
    return sum(m.bit_count() for m in a)


def full():
    assert Path("target/exact").read_bytes() == Path("target/warm").read_bytes()
    lo, hi = [], []
    for k, (j, e, s, ws) in enumerate(read("bounds")):
        assert (k, *details[k][:2]) == (j, e, s)
        s = s.bit_length() - 1
        low, high = (
            sum(unpack(w, s, int(a, 16)) for w, a in enumerate(col))
            for col in zip(*ws, strict=True)
        )
        assert not low & ~truth[j] and not truth[j] & ~high and not high & ~old[j]
        lo.append(low)
        hi.append(high)
    assert len(lo) == len(truth)
    counts = defaultdict(Counter)
    for j, e, z in read("report"):
        for label in ("all", e, len(details[j][2])):
            counts[label].update(z)
    for k in ("all", 428, 5, 6):
        v = counts[k]
        print(k, "closures", v["early"] + v["late_t"] + v["late_q"], sorted(v.items()))
    for label, arr in [("floor", lo), ("answer", truth), ("ceiling", hi)]:
        val = score(arr)[0]
        m, _ = choose(tree("legal"), mass)
        print(label, sizes(arr), val, mass(m))


# Regroup by the first observation with all three letters and three variable
# holes visible. Maps are separated from the solver's compact action codes.
blocks = {}
groups = defaultdict(list)
for j, (e, s, h, ww, r) in enumerate(details):
    d = 0
    for n, step in enumerate(h, 1):
        d += step[1]
        if n >= 3 and d + step[3] >= 7:
            break
    a = tuple(h[:n])
    groups[a].append(j)
    for w in range(24):
        if ww[w // 2][0] & ~s:
            blocks.setdefault((a, w, s.bit_length() - 1), []).append(j)
keys = list(blocks)


def tables(name, summary=True):
    lo = defaultdict(int)
    hi = {a: join(old[j] for j in js) for a, js in groups.items()}
    true = {a: join(truth[j] for j in js) for a, js in groups.items()}
    total = sizes(hi.values())
    asks = 0
    visited = set()
    touched = set()
    answered = 0
    p = 0
    result = None
    counts = Counter()
    rivals = []
    strict = False
    prevturn = -1
    for kind, *row in read(name):
        if kind == "ask":
            turn, cell, j, w, *v = row
            a, idx, s = keys[cell]
            js = blocks[keys[cell]]
            assert j == js[0] and idx == w
            mask, exact, low, high = [unpack(w, s, int(b, 16)) for b in v]
            target = ((1 << 81) - 1) << (729 * w + 81 * S.index(s))
            assert not (
                lo[a] & target & ~low
                or low & ~true[a]
                or true[a] & target & ~high
                or high & ~hi[a]
            )
            assert not (exact & ~mask or exact & (low ^ high))
            if turn != prevturn:
                prior = hi.copy()
                prevturn = turn
            assert mask & ~prior[a] == 0
            lo[a] |= low
            hi[a] = (hi[a] & ~target) | high
            if cell not in visited:
                visited.add(cell)
                touched.update(js)
                counts["words"] += len(js)
                counts["428"] += sum(details[i][0] == 428 for i in js)
            answered += exact.bit_count()
            asks += 1
        elif kind == "support":
            i, m = row
            w, s = divmod(i, 10)
            p |= unpack(w, s, int(m, 16))
        elif kind == "commit":
            _, vec, spread = row
            assert [p.bit_count(), mass(p)] == vec
        elif kind == "rival":
            if row[4] == 0:
                rivals.append(row)
        elif kind == "strict":
            strict = True
        elif kind == "result":
            result = row
    assert result is not None and counts["words"] == result[-1]
    if summary:
        print(
            name,
            "closures",
            sum(result[1:4]),
            result[1:4],
            "calls",
            asks,
            "cells",
            len(visited),
            "rows",
            len(touched),
            "words",
            counts["words"],
            "428",
            counts["428"],
            "exact bits",
            answered,
            "cell support",
            sizes(lo.values()),
            sizes(true.values()),
            sizes(hi.values()),
            "initial",
            total,
        )
    lower = [0] * len(details)
    upper = [0] * len(details)
    for a, js in groups.items():
        for j in js:
            lower[j] = lo[a] & truth[j]
            upper[j] = hi[a] & old[j]
        assert (
            join(lower[j] for j in js) == lo[a] and join(upper[j] for j in js) == hi[a]
        )
    if p:
        return lower, upper, p, spread, rivals, strict
    return lower, upper, result[0]


first = ("L", True, (625,), 3, "S")


def realize(name, summary=True):
    lower, upper, p, spread, rivals, strict = tables(name, summary)
    # Recover a common policy from certified cells under the required first action.
    a = [m if details[j][2][0] == first else 0 for j, m in enumerate(lower)]
    root = tree("legal")
    root.reset(a, short)
    policy = {}
    assert root.score(p, policy=policy)[0] == p.bit_count()
    root.leaves(a, short)
    selected = list(root.replay(p, policy))
    assert (
        join(m for j, m in selected) == p
        and sum(m.bit_count() for j, m in selected) == p.bit_count()
    )
    return [(i, j) for j, m in selected for i in bits(m)], (
        lower,
        upper,
        p,
        spread,
        rivals,
        strict,
    )


def first_check(name):
    rows, (lower, upper, p, k, rivals, strict) = realize(name)
    print("fixed", first, len(rows), mass(p), "spread", k, "strict", strict)
    root = tree("legal")
    ban = next(i for i, a in enumerate(root.actions) if a[0] == first)
    root.reset(upper if strict else lower, short)

    def charge(m):
        return m.bit_count() + (k - 1) * (m & ~p).bit_count(), mass(m) + (k - 1) * mass(
            m & ~p
        )

    assert len(rivals) == (2 if strict else 1)
    for i, (_, ab, pt, q, *_) in enumerate(rivals):
        assert ab[i] == 1 and pt == [p.bit_count(), mass(p)]

        def price(m):
            x, y = charge(m)
            return (x if i == 0 else y), y, x

        a, b = choose(root, price, ban=ban)
        print("rival", i, charge(a), root.actions[b][0])
        if name == "before" and not i:
            assert q[i] == 6638 and charge(a)[i] == 6681 == pt[i]
            wrong = tree("blindQ")
            wrong.reset(upper, short)
            bad, _ = choose(wrong, price, ban=ban)
            assert charge(bad)[i] == 6638
            print(
                "REJECT historical #344", q[i], charge(a)[i], "withheld", charge(bad)[i]
            )
            return
        if strict:
            assert charge(a)[i] <= q[i] < pt[i]
        else:
            assert charge(a)[i] >= q[i] >= pt[i]


def verify_curve():
    lo, hi, curve = tables("stagecurve")
    expected = [
        list(map(int, row.split()[1:3]))
        for row in open("../incremental_refill/evidence/rounded")
        if row.startswith("vertex")
    ][-9:]
    assert curve == expected
    for name, answer in [
        ("curve", curve),
        ("wait", curve),
        ("rounded", curve[-1:]),
        ("uniform", curve[:1]),
    ]:
        assert tables(name)[2] == answer
    root = tree("legal")
    for subset in [lo, hi]:
        root.reset(subset, short)
        points = [[x, y] for x, y, k, m in frontier(root)]
        assert points == curve
        print("matched", points)


if __name__ == "__main__":
    full()
    print("groups", len(groups), "cells", len(keys))
    for name in ["before", "stagefirst11", "stagefirst21", "stagefirst22"]:
        first_check(name)
    verify_curve()
