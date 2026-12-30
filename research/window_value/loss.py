"""Sharp adversarial regret for independent world prices, under a shelf budget."""

from collections import Counter, defaultdict
import json
from itertools import combinations
from data import menu, inventory, histories, first


def weight(w):
    def f(i):
        return 16 if i in (0, 9) else 34

    s, t, q = map(int, str(w % 1000).zfill(3))
    return f(s) * f(t) * (1 if q in (0, 9) else 2)


def assess():
    data = histories()
    groups = defaultdict(dict)
    private = {}
    shared = []
    counts = Counter()
    for w, j, k, z, items in menu():
        key = (str(data[j][2][:k]), w // 100 % 10)
        assert first(data[j][2]) == (k, z)
        by = defaultdict(set)
        exits = defaultdict(set)
        mask = defaultdict(int)
        for a, v, m in items:
            assert data[a][2][:k] == data[j][2][:k] and data[a][1] == 1 << key[1]
            by[a].add(v)
            exits[v].add(a)
            mask[a] |= m
        hard = set()
        for a, vs in by.items():
            counts["pairs"] += 1
            unique = sorted(v for v in vs if len(exits[v]) == 1)
            if unique:
                hard.add(a)
                private.setdefault(a, (w, unique[0]))
            else:
                assert len(vs) == 1
                shared.append((w, a, sorted(exits[next(iter(vs))])))
        counts["unique outcomes"] += sum(len(t) == 1 for t in exits.values())
        counts["outcomes"] += len(exits)
        groups[key][w] = (
            mask,
            hard,
            {a: len(t) for a, t in by.items()},
            len(exits),
            exits,
        )
    assert len(private) == 91
    with open("target/necessity", "w") as out:
        for a, (w, v) in sorted(private.items()):
            print(json.dumps([a, w, v], separators=(",", ":")), file=out)
    print("totals", dict(counts), "shared-only pairs", shared)
    return groups


def union(ids, mask):
    m = 0
    for i in ids:
        m |= mask.get(i, 0)
    return m


def solve(groups):
    # Per group and size, count shelves and store their individual regret totals.
    pool = set()
    parts = []
    published = inventory(77)
    older = 0
    oldlost = []
    for key, worlds in sorted(groups.items()):
        ids = sorted(set().union(*(set(mask) for mask, *_ in worlds.values())))
        assert not pool.intersection(ids)
        pool.update(ids)
        trials = []
        for k in range(1, len(ids) + 1):
            for shelf in combinations(ids, k):
                S = set(shelf)
                missed = []
                cells = 0
                for w, (mask, hard, _, total, exits) in worlds.items():
                    if S.isdisjoint(mask) or union(S, mask) != union(mask, mask):
                        break
                    if not hard <= S:
                        missed.append(w)
                        cells += sum(S.isdisjoint(owners) for owners in exits.values())
                    else:
                        # Of the histories without private outcomes, none is
                        # needed when remaining histories cover the world.
                        assert all(S & owners for owners in exits.values())
                else:
                    trials.append((shelf, len(missed), sum(map(weight, missed)), cells))
                    if S == published.intersection(ids):
                        older += 1
                        oldlost.extend(missed)
        parts.append(trials)
    assert len(pool) == 91 and older == len(groups) and len(oldlost) == 308
    print(
        "published",
        len(oldlost),
        sum(map(weight, oldlost)),
        "total mass",
        sum(weight(w) for part in groups.values() for w in part),
    )
    tally = {0: 1}
    for trials in parts:
        nxt = Counter()
        for n, c in tally.items():
            for ids, *_ in trials:
                nxt[n + len(ids)] += c
        tally = nxt
    print("counts", sorted(tally.items()))
    assert min(tally) == 77
    with open("target/lists", "w") as out:
        for name, order in [
            ("world", (0, 1, 2)),
            ("mass", (1, 0, 2)),
            ("outcome", (2, 0, 1)),
        ]:
            dp = {0: ((0, 0, 0), ())}
            for trials in parts:
                nxt = {}
                for k, (v, keep) in dp.items():
                    for ids, *cost in trials:
                        n = k + len(ids)
                        c = tuple(x + y for x, y in zip(cost, v, strict=True))
                        item = (c, tuple(sorted(keep + ids)))

                        def key(p):
                            return tuple(p[0][h] for h in order) + (p[1],)

                        if n not in nxt or key(item) < key(nxt[n]):
                            nxt[n] = item
                dp = nxt
            print(name, [(n, *vals) for n, (vals, s) in sorted(dp.items())])
            for n, (vals, s) in sorted(dp.items()):
                print(name, n, *vals, *s, file=out)
    print("kept from published", len(set(published) & set(dp[77][1])))


if __name__ == "__main__":
    solve(assess())
