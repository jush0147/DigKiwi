"""Window restriction of #361. Pairs are indexed by (world, history)."""

import numpy as np
import json
import lzma
import sys
from collections import defaultdict, Counter
from pathlib import Path

PRE = Path("../terminal_price")
sys.path.insert(0, str(PRE))
from tree import WORDS, TYPES
from overlap import first
from fixed import legacy


def setup(i):
    w = WORDS[i // 1000]
    return "SJILTI" + w + next(c for c in "JOSZ" if c not in w), "4872" + str(
        i % 1000
    ).zfill(3)


def array(name):
    return np.load(PRE / "target" / (name + ".npy"), mmap_mode="r")


def inventory(n):
    with open(PRE / "evidence" / "inventory") as f:
        for line in f:
            mode, k, score, *ids = map(int, line.split())
            if mode == 1 and k == n:
                return set(ids)
    raise ValueError(n)


def histories():
    with lzma.open("../refill_composition/evidence/data.xz") as f:
        return list(map(json.loads, f))


def extract():
    rows = histories()
    ref = legacy()
    groups = {}
    for w, j in enumerate(ref):
        if j < 0:
            continue
        p = rows[j][2]
        k, _ = first(p)
        groups[w] = str(p[:k])
    j, i, d, links, rev, hits, b, st = map(
        array, ("j", "i", "d", "links", "rev", "hits", "caps", "states")
    )
    cut = [str(p[: first(p)[0]]) for e, s, p, _ in rows]
    keep = np.array(
        [groups.get(w) == cut[a] for a, w in zip(j.tolist(), i.tolist(), strict=True)]
    )
    yes = keep[rev]
    L = links[yes]
    H = hits[yes]
    assert len(set(L[:, 0])) == 91 and len(set(L[:, 1])) == 7256
    out = defaultdict(dict)
    for (a, w, t, y), m in zip(L.tolist(), H.tolist(), strict=True):
        c, g, h, n = st[y].tolist()
        cap = tuple(x for x in b[c].tolist() if x)
        key = (n, g, TYPES[h], cap)
        assert out[w].setdefault((a, key), m) == m
    with open("target/menu", "w") as f:
        for w, pairs in sorted(out.items()):
            values = [[a, *v, m] for (a, v), m in sorted(pairs.items())]
            print(
                json.dumps(
                    [w, int(ref[w]), *first(rows[ref[w]][2]), values],
                    separators=(",", ":"),
                ),
                file=f,
            )
    print(len(L), len(set(L[:, 3])), len(out), sum(map(len, out.values())))


def menu():
    with open("target/menu") as f:
        for w, j, k, z, values in map(json.loads, f):
            yield (
                w,
                j,
                k,
                z,
                [(a, (n, g, h, tuple(b)), m) for a, n, g, h, b, m in values],
            )


def summary():
    import statistics as stats

    sizes = []
    counts = Counter()
    owners = Counter()
    uniq = set()
    shelf = inventory(77)
    times = Counter()
    misses = Counter()
    for w, j, k, z, values in menu():
        cards = defaultdict(set)
        for a, v, m in values:
            cards[v].add(a)
            times[k, v[0], v[1]] += 1
        owners.update(map(len, cards.values()))
        uniq.update(next(iter(o)) for o in cards.values() if len(o) == 1)
        sizes.append(len(cards))
        nset = {v[0] for v in cards}
        counts.update(
            dict(
                world=1,
                cards=len(cards),
                multiple=int(len(cards) > 1),
                multi_j=int(len(set(a for a, v, m in values)) > 1),
                mixed=int(len(nset) > 1),
            )
        )
        for name, F in [("all", lambda v: True), ("low", lambda v: len(v[3]) <= 6)]:
            lost = [v for v, js in cards.items() if F(v) and js.isdisjoint(shelf)]
            misses[name] += len(lost)
            misses[name + " worlds"] += int(bool(lost))
    print(counts, owners, len(uniq), sorted(uniq - set(shelf)), misses)
    print(stats.median(sizes), max(sizes), np.quantile(sizes, [0.75, 0.9, 0.95, 0.99]))
    print(sorted(times.items()))


if __name__ == "__main__":
    extract()
    summary()
