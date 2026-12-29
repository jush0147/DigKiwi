"""Independent forward enumeration to S using the project's full Stacker state.
No old-exit prefilter. Compare sets of entire paths through the S dig.
"""

import sys
from collections import defaultdict
from multiprocessing import Pool

from worlds import S, bits, details, p

sys.path.insert(0, "../contact_transfer")
from native import invoke, query
from study import static


def batch(keys):
    return [
        (k, [(bool(d), tuple(v)) for d, v in raw])
        for k, raw in zip(keys, invoke("native", (query(*k, False) for k in keys)), strict=True)
    ]


def main(pool):
    old = set()
    ends = set()
    memo = {}
    q = [((), 3, "L", (513,), 0, s) for s in S]
    for n, c in enumerate("SJILTI"):
        req = defaultdict(list)
        for path, g, h, b, d, s in q:
            x = (4, 8, 7, 2, s)[d]
            for z in sorted({h, c}):
                if n > d and not static(list(b), x, z):
                    continue
                req[b, g, x, z].append((path, c if z != c else h, d, s))
        unseen = sorted(set(req) - memo.keys())
        for block in pool.imap(batch, (unseen[i : i + 48] for i in range(0, len(unseen), 48))):
            memo.update(block)
        q = []
        for key, rows in req.items():
            b, g, x, z = key
            for dug, v in memo[key]:
                zero = sum(a.bit_count() for a in v) == 4 + sum(a.bit_count() for a in b)
                ng = 9 if zero else max(3, g - dug)
                for path, h, d, s in rows:
                    if n > d and not dug:
                        continue
                    a = path + ((z, dug, v, ng, h),)
                    j = d + dug
                    if j == 3 and dug:
                        old.add(a)
                    if j == 5:
                        ends.add((s, a))
                    else:
                        q.append((a, ng, h, v, j, s))
        print(
            "locks",
            n + 1,
            "unresolved",
            len(q),
            "queries",
            len(memo),
            "old",
            len(old),
            "through S",
            len(ends),
            flush=True,
        )
    assert old == set(map(tuple, p))
    expected = {(s, tuple(path)) for _, m, path, _, _ in details for s in bits(m)}
    assert len(ends) == len(details) == len(expected) and ends == expected
    print("native equality", len(old), len(ends))


if __name__ == "__main__":
    with Pool(3) as pool:
        main(pool)
