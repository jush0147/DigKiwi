"""Which #350 successes have to be sacrificed? Test every old case."""

import numpy as np
import json
import lzma
from fixed import legacy
from tree import WORDS, pieces
from priority import tree_data


def prior():
    win = np.zeros(24000, int)
    with (
        lzma.open("../incremental_refill/evidence/keys.xz") as f,
        lzma.open("../split_refill/evidence/handoff.xz") as g,
    ):
        for label in map(json.loads, f):
            mode, w, stq, e, j = label["tag"].split(".")
            if mode != "best":
                continue
            win[WORDS.index(w) * 1000 + int(stq)] = json.loads(next(g))[2]
        assert not next(g, None)
    assert np.bitwise_count(win).sum() == 13007
    return win


def main():
    data = pieces()
    t, d, _ = tree_data()
    ref = legacy()
    old = ref[t.i]
    win = (prior()[t.i] >> t.x) & 1
    for h in ("exit", 3, 0):
        mapping = {}
        prefix = np.array(
            [
                e if h == "exit" else mapping.setdefault(str(p[:h]), len(mapping))
                for e, s, p, _ in data
            ]
        )
        use = (old >= 0) & (prefix[t.j] == prefix[old])
        for keep in (0, 1):
            cost = 157465
            val = use * (cost * (1 + keep * d * win) + d)
            top = t.evaluate(val, True)[5]
            assert top // cost == 65304 + keep * 13007
            p = t.selected(5)
            assert use[p].all() and len(p) == 65304 and win[p].sum() == 13007
            lost = int(((1 - d[p]) * win[p]).sum())
            assert keep == 0 or not lost
            print(
                h,
                keep,
                "D",
                top % cost,
                "lost",
                lost,
                "gained",
                int((d[p] * (1 - win[p])).sum()),
                "weighted",
                int((t.w[p] * d[p]).sum()),
                flush=True,
            )
            if h == 3 and keep:
                np.save("target/preserve.npy", p)


if __name__ == "__main__":
    main()
