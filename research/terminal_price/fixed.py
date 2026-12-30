"""Preserve the identity of every #338 success, and progressively fix its route."""

import json
import lzma
import numpy as np
from priority import tree_data
from tree import WORDS, pieces


def legacy():
    old = np.full(24000, -1, int)
    with lzma.open("../incremental_refill/evidence/keys.xz", "rt") as f:
        for label in map(json.loads, f):
            mode, w, stq, e, j = label["tag"].split(".")
            if mode == "best":
                i = WORDS.index(w) * 1000 + int(stq)
                assert old[i] == -1
                old[i] = int(j)
    assert (old >= 0).sum() == 7256
    return old


def compare():
    data = pieces()
    t, d, small = tree_data()
    ref = legacy()
    old = ref[t.i]
    cost = 157465
    total = 7256 * 9
    for h in [6, 5, 4, 3, 2, 1, 0]:
        mapping = {}
        # Shorter paths have already reached S. Their remaining steps
        # belong to the unrestricted physical suffix, even for h=6.
        prefix = np.array(
            [mapping.setdefault(str(p[:h]), len(mapping)) for e, s, p, _ in data]
        )
        use = (old >= 0) & (prefix[t.j] == prefix[old])
        val = use * (cost + d)
        late = small.evaluate(val.reshape(-1, 9).sum(axis=1))[5]
        top = t.evaluate(val, True)[5]
        assert late // cost == top // cost == total
        if h == 6:
            assert (use == (old == t.j)).all()
        p = t.selected(5)
        assert use[p].all() and len(p) == total
        print(
            "fixed through",
            h,
            "late",
            late % cost,
            "live",
            top % cost,
            "changed S",
            int((old[p] != t.j[p]).sum()),
            flush=True,
        )
        if h == 3:
            np.save("target/fixed.npy", p)
            assert int(d[p].sum()) == top % cost
            print("fixed weighted", int(t.w[p].sum()), int((t.w[p] * d[p]).sum()))
    t.evaluate(cost + d, True)
    p = t.selected(5)
    print(
        "free",
        len(p),
        int(d[p].sum()),
        "new cases",
        int((old[p] < 0).sum()),
        "new STQ words",
        len(set(t.i[p][old[p] < 0])),
    )
    np.save("target/free.npy", p)
    t.evaluate(t.w // 8 * (965935104 + 1 + d), True)
    p = t.selected(5)
    print(
        "rounded",
        len(p),
        int(d[p].sum()),
        int(t.w[p].sum()),
        int((t.w[p] * d[p]).sum()),
    )
    np.save("target/rounded.npy", p)


if __name__ == "__main__":
    compare()
