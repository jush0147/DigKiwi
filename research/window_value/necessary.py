"""Generate explicit compulsory witnesses, then brute force all subsets of the 14 extras."""

from data import inventory, menu
from loss import weight
from collections import Counter, defaultdict
import numpy as np


def audit():
    core = inventory(77)
    witnesses = {}
    lost = defaultdict(set)
    fee = Counter()
    by_num = Counter()
    one = Counter()
    n = 0
    for w, j, k, z, values in menu():
        hist = {a for a, v, m in values}
        if len(hist) == 1:
            witnesses.setdefault(next(iter(hist)), (w, "Q"))
        for x in range(10):
            alt = {a for a, v, m in values if m >> x & 1}
            if alt:
                assert alt & core
                n += 1
                if len(alt) == 1:
                    witnesses.setdefault(next(iter(alt)), (w, str(x)))
        assert hist & core
        if not hist <= core:
            lost[w] = hist - core
            by_num[len(lost[w])] += 1
            for a in lost[w]:
                unique = {v for b, v, m in values if b == a} - {
                    v for b, v, m in values if b != a
                }
                assert unique
                fee[a] += len(unique)
                one[a] += 1
    assert n == 26634 and set(witnesses) == core and len(lost) == 308
    print(
        "core",
        len(core),
        Counter("Q" if v == "Q" else "X" for _, v in witnesses.values()),
        n,
    )
    print("lost", sorted(by_num.items()))
    print("optional", [(a, one[a], fee[a]) for a in sorted(one)])
    with open("target/compulsory", "w") as f:
        for a, (w, m) in sorted(witnesses.items()):
            print(a, w, m, file=f)
    ids = sorted(one)
    assert len(ids) == 14
    at = np.arange(1 << len(ids))
    costs = np.zeros((2, len(at)), np.int64)
    for w, S in lost.items():
        need = sum(1 << ids.index(a) for a in S)
        missing = (at & need) != need
        costs[0] += missing
        costs[1] += missing * weight(w)
    for line in open("target/lists"):
        name, k, c, m, v, *path = line.split()
        if name != "world":
            continue
        row = costs[:, np.bitwise_count(at) == int(k) - 77]
        assert row.min(axis=1).tolist() == [int(c), int(m)]
        print(
            k,
            c,
            m,
            "optimal counts",
            int((row[0] == int(c)).sum()),
            int((row[1] == int(m)).sum()),
        )


if __name__ == "__main__":
    audit()
