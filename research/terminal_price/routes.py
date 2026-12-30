"""Select one physical route per successful case and request scalar commands."""

import json
import subprocess
import numpy as np
from tree import inputs, WORDS, TYPES, maximize, firstbest


def setup(i):
    w = WORDS[i // 1000]
    seq = "SJILTI" + w + next(c for c in "JOSZ" if c not in w)
    return seq, "4872" + str(i % 1000).zfill(3)


def plan():
    data, b, st, links, j, i, rev = inputs()
    d = np.load("target/d.npy")
    hits = np.load("target/hits.npy")
    priced = np.load("target/priced.npy")
    code = np.zeros(len(j), np.uint16)
    for label in ["window", "fixed", "preserve", "free", "rounded", "low3-0", "low3-1"]:
        idx = np.load("target/" + label + ".npy")
        if label.startswith("low3"):
            best = maximize(priced, rev, len(j))
            source = firstbest(priced, rev, best)[idx]
            x = np.full(len(idx), -1)
            goal = best[idx]
            atom = idx
        else:
            atom = idx // 9
            x = idx % 9
            x += x >= i[atom] % 10
            goal = d[atom] >> x & 1
            source = firstbest(code[rev], rev, code)[atom]
            for col in range(10):
                k = (x == col) & (goal == 1)
                matches = (hits >> col) & 1
                loc = np.flatnonzero(matches)
                out = np.full(len(j), len(rev))
                np.minimum.at(out, rev[loc], loc)
                source[k] = out[atom[k]]
            assert ((hits[source] >> x) & 1 == goal).all()
        assert (rev[source] == atom).all()
        for a, r, x0, z in zip(
            atom.tolist(), source.tolist(), x.tolist(), goal.tolist(), strict=True
        ):
            j0, i0, t, y = links[r].tolist()
            c, g, h, n = st[y].tolist()
            v = b[c].tolist()
            while v and v[-1] == 0:
                v.pop()
            yield [label, a, j0, i0, x0, t, n, g, TYPES[h], v, int(z)]


def recover():
    meta = list(plan())
    cached = {}
    ids = []
    with open("target/asks", "w") as f:
        data = inputs()[0]
        for label, a, j, i, x, t, n, g, h, v, z in meta:
            seq, garbage = setup(i)
            if x >= 0 and z:
                garbage += str(x)
            row = json.dumps(
                [data[j][2], seq, garbage, t, n, g, h, v, len(garbage) == 8],
                separators=(",", ":"),
            )
            if row not in cached:
                print(row, file=f)
                cached[row] = len(cached)
            ids.append(cached[row])

    print("requests", len(meta), len(cached), flush=True)
    with open("target/asks") as inp, open("target/buttons", "w") as out:
        subprocess.run(["target/release/restore"], stdin=inp, stdout=out, check=True)
    with open("target/buttons") as f:
        keys = list(map(json.loads, f))
    assert len(keys) == len(cached)
    with open("target/routes", "w") as out:
        for entry, at in zip(meta, ids, strict=True):
            print(json.dumps(entry + [keys[at]], separators=(",", ":")), file=out)


if __name__ == "__main__":
    recover()
