"""Reconstruct all handoffs in #350's order using the native replay engine."""

from collections import Counter
import json
import lzma
import sys

sys.path.insert(0, "../multi_return")
from replay import run

PIECES = "IJLOSTZ"


def rows():
    with lzma.open("../incremental_refill/evidence/keys.xz") as f:
        raw = [a for a in map(json.loads, f) if a["tag"].startswith("best.")]
    with lzma.open("../split_refill/evidence/handoff.xz") as f:
        return list(zip(raw, map(json.loads, f), strict=True))


def prepare():
    data = rows()
    source = run([a for a, _ in data])
    stats = Counter()
    states = {}
    cases = []
    queue = []
    for j, (a, (old, one, union, single, m, keys, catalog)) in enumerate(data):
        assert m == len(catalog)
        t = source[a["tag"]]
        d, g = t[-3][:2]
        assert d + g >= 8 and sum(t[-2][:2]) >= 9
        n = len(a["keys"])
        assert n in (8, 9)
        assert len(set(a["pieces"][6:10])) == 4 and set(a["pieces"][6:10]) == set(
            "JOSZ"
        )
        assert a["pieces"][:6] == "SJILTI"
        q = int(a["garbage"][6])
        assert t[-1][0] == 7 and t[-1][4] == a["pieces"][n]
        stats["world", n, min(d + g, 10)] += 1
        cases.append(dict(n=n, visible=d + g, q=q, ids=[], old=None))
        for z, (mask, ks) in enumerate(catalog):
            raw = dict(a, tag=f"{j}.{z}", keys=a["keys"][:-2] + ks)
            queue.append((j, z, mask, raw))
    assert len(cases) == 7256 and len(queue) == 23805
    for i in range(0, len(queue), 256):
        batch = queue[i : i + 256]
        paths = run([a for j, z, m, a in batch])
        for j, z, mask, a in batch:
            t = paths[a["tag"]]
            orig = source[data[j][0]["tag"]]
            assert all(u[:2] == v[:2] for u, v in zip(t, orig, strict=True))
            d, g, b, h, c, _ = t[-1]
            assert t[-1][3:] == orig[-1][3:]
            assert all(len(k) <= 40 for k in a["keys"])
            cfg = cases[j]
            if b == orig[-1][2]:
                assert cfg["old"] is None
                cfg["old"] = z
            height = max([v + 1 for v, row in enumerate(b) if row] + [0])
            stats["height", height, g] += 1
            state = (tuple(b), g, h, c)
            ix = states.setdefault(state, len(states))
            assert ix not in cfg["ids"]
            cfg["ids"].append(ix)
    assert all(a["old"] is not None for a in cases)
    with open("target/cases", "w") as f:
        for a in cases:
            print(json.dumps(a, separators=(",", ":")), file=f)
    with open("target/states", "w") as f:
        for state in states:
            print(json.dumps(state, separators=(",", ":")), file=f)
    print(
        "unique states",
        len(states),
        "max candidates",
        max(len(a["ids"]) for a in cases),
    )
    print(sorted(stats.items()))


if __name__ == "__main__":
    prepare()
