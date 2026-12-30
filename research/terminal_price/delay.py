"""Force zero, one, two or three extra old locks after Z, up to S."""

from collections import Counter, defaultdict
import numpy as np
from tree import pieces
from fixed import legacy
from preserve import prior
from overlap import first


def measure():
    data = pieces()
    ref = legacy()
    old = prior()
    j, i, d = [np.load("target/" + s + ".npy") for s in ("j", "i", "d")]
    lookup = {
        (a, w): m
        for a, w, m in zip(j.tolist(), i.tolist(), d.tolist(), strict=True)
        if ref[w] == a
    }
    feasible = defaultdict(lambda: [0, 0, 0, 0])
    for a, w, m in zip(j.tolist(), i.tolist(), d.tolist(), strict=True):
        if ref[w] < 0:
            continue
        path = data[ref[w]][2]
        k, reset = first(path)
        if not reset:
            continue
        for wait in range(4):
            if data[a][2][: k + wait] == path[: k + wait]:
                feasible[w][wait] |= m
    result = defaultdict(Counter)
    for w, masks in sorted(feasible.items()):
        k, reset = first(data[ref[w]][2])
        assert reset and masks[-1] == lookup[ref[w], w]
        assert not int(old[w]) & ~masks[-1]
        assert all(not b & ~a for a, b in zip(masks, masks[1:]))
        for group in (k, 0):
            result[group].update(
                dict(
                    worlds=1,
                    old=int(old[w]).bit_count(),
                    lost_worlds=int(masks[0] != masks[1]),
                )
            )
            result[group].update({key: a.bit_count() for key, a in enumerate(masks)})
    for k, values in sorted(result.items()):
        print(k, dict(values))
    assert len(feasible) == 6993
    totals = [13007 - result[0]["old"] + result[0][t] for t in range(4)]
    print("all with unchanged non-Z", totals)
    assert totals[0] == 26344


if __name__ == "__main__":
    measure()
