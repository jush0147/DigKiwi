"""Replay every successful route, including its claimed extension if any."""

import itertools
import json
import sys
from collections import Counter
import numpy as np
from fixed import legacy
from preserve import prior
from overlap import first
from tree import pieces
from routes import setup

sys.path.insert(0, "../multi_return")
from replay import run


def item(row):
    label, a, j, i, x, t, n, g, h, b, z, keys = row
    word, holes = setup(i)
    if x >= 0:
        holes += str(x)
    while len(holes) < 100:
        holes += str((int(holes[-1]) + 1) % 10)
    assert all(s != v for s, v in zip(holes, holes[1:]))
    assert max(map(len, keys)) <= 40
    return dict(
        tag=f"{label}.{i}.{x}",
        keys=keys,
        pieces=word + "IJLOSTZ" * 2,
        garbage=holes,
        start=[[513] + [0] * 8, 3, 0, "L"],
    )


def check(native):
    data = pieces()
    old = legacy()
    win = prior()
    premium = set(np.fromfile("target/premium", "<u4").tolist())
    assert len(premium) == 55256
    j0, i0, d = [np.load("target/" + s + ".npy") for s in ("j", "i", "d")]
    low = np.unpackbits(np.fromfile("target/low3.bits", np.uint8))
    with open("target/routes") as f:
        for label, group in itertools.groupby(map(json.loads, f), lambda x: x[0]):
            selected = np.load("target/" + label + ".npy").tolist()
            seen = set()
            ledger = {}
            count = Counter()
            cases = []
            while rows := list(itertools.islice(group, 512)):
                items = list(map(item, rows))
                if native:
                    traces = run(items)
                for r, it in zip(rows, items, strict=True):
                    tag, a, j, i, x, t, n, g, h, b, z, keys = r
                    assert (i, x) not in seen and j0[a] == j and i0[a] == i
                    seen.add((i, x))
                    cases.append(a if x < 0 else a * 9 + x - int(x > i % 10))
                    e, m, path, _ = data[j]
                    assert m == 1 << (i // 100 % 10)
                    assert path[0][2] == ([529, 24] if x < 0 else [625])
                    assert len(path) < t < n <= 9 and len(keys) == n + int(x >= 0 and z)
                    if x < 0:
                        code = sum(v << (10 * k) for k, v in enumerate(b[:3]))
                        assert int(code in premium) == z == low[a]
                    else:
                        assert (d[a] >> x) & 1 == z
                        if tag in ("window", "fixed", "preserve"):
                            assert old[i] >= 0 and data[old[i]][2][:3] == path[:3]
                            if tag != "fixed":
                                assert z >= (win[i] >> x) & 1
                            if tag == "window":
                                prev = data[old[i]][2]
                                cut, reset = first(prev)
                                assert path[:cut] == prev[:cut]
                    wt = 1
                    for k, c in enumerate(it["garbage"][4 : 7 + int(x >= 0)]):
                        edge = c in "09"
                        wt *= (
                            (1 if edge else 2)
                            if k == 2 + int(x >= 0)
                            else (16 if edge else 34)
                        )
                    count.update(
                        dict(locks=len(keys), A=1, B=z, mass=wt, premium=z * wt)
                    )
                    if not native:
                        continue
                    trace = traces[it["tag"]]
                    assert trace[-1][0] == 7 + int(x >= 0 and z)
                    assert trace[n][:4] == [7, g, b + [0] * (15 - len(b)), h]
                    assert (trace[t - 1][0], trace[t][0], trace[n - 1][0]) == (5, 6, 6)
                    assert trace[len(path)][0] == 5 and trace[len(path) - 1][0] == 4
                    for k, (piece, dig, cap, ng, nh) in enumerate(path):
                        assert trace[k][6] == piece and trace[k][8] == dig
                        assert trace[k + 1][1:4] == [
                            ng,
                            cap + [0] * (15 - len(cap)),
                            nh,
                        ]
                    for k, key in enumerate(keys):
                        dug, height = trace[k][:2]
                        obs = (
                            tuple(keys[:k]),
                            it["pieces"][: min(9, k + 6)],
                            it["garbage"][: min(7 + int(x >= 0), dug + height)],
                        )
                        assert ledger.setdefault(obs, key) == key
            assert selected == cases
            if label in ("window", "fixed", "preserve"):
                assert len(seen) == 65304
            print(label, dict(count), len(ledger), flush=True)


if __name__ == "__main__":
    check("cached" not in sys.argv)
