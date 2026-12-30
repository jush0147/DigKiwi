"""A common binary terminal score suffices. Resolve conflicting uses of a feature."""

from collections import defaultdict
from mw import optimize
import json
from data import menu, inventory
from loss import weight


def load():
    shelf = inventory(77)
    affected = {}
    for w, j, k, z, V in menu():
        if any(a not in shelf for a, v, m in V):
            affected[w] = [(a in shelf, v) for a, v, m in V]
    assert len(affected) == 308
    return affected


def solve(affected, key, weighted):
    prices = {w: weight(w) if weighted else 1 for w in affected}
    ids = {}
    feature = []

    def code(v):
        h = key(v)
        if h not in ids:
            ids[h] = len(ids)
            feature.append(h)
        return ids[h]

    kept = {w: {code(v) for ok, v in V if ok} for w, V in affected.items()}
    lost = {
        w: {code(v) for ok, v in V if not ok} - kept[w] for w, V in affected.items()
    }
    users = defaultdict(set)
    for w, S in kept.items():
        for v in S:
            users[v].add(w)
    active = frozenset(w for w, L in lost.items() if L)
    # A world can win one point if one of its lost features is free of
    # every retained use in the chosen set. Remove redundant blockers.
    conflicts = {}
    for w in sorted(active):
        blockers = {frozenset(users[v] & active) for v in lost[w]}
        if frozenset() not in blockers:
            conflicts[w] = sorted(
                [t for t in blockers if not any(r < t for r in blockers)],
                key=lambda t: (len(t), sorted(t)),
            )

    def value(S):
        return sum(prices[w] for w in sorted(S))

    winners, visited = optimize(active, conflicts, prices)
    premium = []
    for w in sorted(winners):
        if not lost[w].intersection(premium):
            premium.append(
                next(i for i in sorted(lost[w]) if users[i].isdisjoint(winners))
            )
    test = {
        w for w in lost if kept[w].isdisjoint(premium) and lost[w].intersection(premium)
    }
    assert test == winners
    return (
        len(active),
        len(conflicts),
        len(winners),
        value(winners),
        visited,
        sorted(active - winners),
        [feature[v] for v in premium],
        {w: [sorted(o) for o in opts] for w, opts in conflicts.items()},
    )


def main():
    rows = load()
    with open("target/pricing", "w") as out:
        for name, key in [("state", lambda v: v), ("board", lambda v: v[-1])] + [
            ("bottom" + str(k), lambda v, k=k: v[-1][:k]) for k in (4, 3, 2, 1)
        ]:
            for weighted in (False, True):
                r = solve(rows, key, weighted)
                print(name, int(weighted), *r[:5], "features", len(r[6]), flush=True)
                print(json.dumps([name, weighted, *r], separators=(",", ":")), file=out)


if __name__ == "__main__":
    main()
