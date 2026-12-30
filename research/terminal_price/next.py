"""Deduplicate required (board,G,piece) queries, then recover per-link masks."""

import json
import subprocess
import sys
import numpy as np
from tree import inputs, TYPES, WORDS, unique


def current(links, states):
    choices = np.array(
        [
            [TYPES.index(c) for c in w + next(v for v in "JOSZ" if v not in w)]
            for w in WORDS
        ]
    )
    return choices[links[:, 1] // 1000, states[links[:, 3], 3] - 6]


def main():
    data, b, st, links, j, i, rev = inputs()
    v = links[:, 3]
    c = current(links, st)

    def key(p):
        return 7 * (10 * st[v, 0] + st[v, 1]) + p

    keys, back = unique(np.concatenate((key(c).astype(np.int32), key(st[v, 2]))))
    print("queries", len(keys), "terminal rows", len(b))
    with open("target/questions", "w") as out:
        for k in keys.tolist():
            r, p = divmod(k, 7)
            idx, g = divmod(r, 10)
            print(
                json.dumps([b[idx].tolist(), g, TYPES[p]], separators=(",", ":")),
                file=out,
            )
    with open("target/questions") as f, open("target/moves", "w") as out:
        subprocess.run(
            ["target/release/next", *sys.argv[1:]], stdin=f, stdout=out, check=True
        )
    masks = np.loadtxt("target/moves", dtype=np.uint16)
    assert len(masks) == len(keys)
    r, s = np.split(back, 2)
    hits = masks[r] | masks[s]
    # Top X cannot repeat Q.
    hits &= (1023 ^ (1 << (links[:, 1] % 10))).astype(np.uint16)
    np.save("target/hits.npy", hits)
    feasible = np.zeros(len(j), np.uint16)
    np.bitwise_or.at(feasible, rev, hits)
    np.save("target/d.npy", feasible)
    print("D masks", len(feasible), int(np.bitwise_count(feasible).sum()))


if __name__ == "__main__":
    main()
