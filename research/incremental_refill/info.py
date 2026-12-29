"""Lost commitments with one hidden hole. All other coordinates held fixed."""

import json
from collections import Counter, defaultdict

import numpy as np

from factors import Z, compile_all, maxima
from model import (
    ELEVEN,
    N,
    S,
    W,
    bits,
    data,
    details,
    join,
    minimal,
    short,
    small,
    solve,
    worlds,
)


def before(path, mode):
    d = 0
    for i, (_, dig, b, g, h) in enumerate(path, 1):
        d += dig
        if (d + g >= 7 and (mode != "late" or i >= 4)) or (mode == "exit" and d == 3):
            return tuple(path[:i])
    raise AssertionError()


def qgroups(y, mode, exit_id=None):
    groups = defaultdict(int)
    for j, (e, s, path, ww, r) in enumerate(details):
        if exit_id is None or e == exit_id:
            key = before(path, mode)
            groups[key] |= y[j]
    return list(groups.values())


def adjacent_pairs(groups):
    # Each block has fixed UVW,S,T and nine possible Q.
    rows = [0] * N
    for m in groups:
        for i in range(0, N, 9):
            z = m >> i & 511
            for j in bits(z):
                rows[i + j] |= z
    return {(i, 9 * (i // 9) + j) for i, x in enumerate(rows) for j in bits(x) if j > i % 9}


def coefficients(old, y):
    arms = compile_all(old, y)
    f = next(a for a in arms if a.id == 399)
    b = next(a for a in f.bs if a.id == 417)
    c = next(a for a in b.cs if 444 in a.exits)
    assert c.exits == [443, 444]
    opt = maxima(d.table(f.mask) for d in b.cs)
    assert np.all(b.table(f.mask) == maxima(k.table(f.mask) for k in f.bs))
    slim = maxima(d.table(Z(ELEVEN), False) for d in b.cs)
    assert np.all(b.table(Z(ELEVEN), False) == maxima(k.table(Z(ELEVEN), False) for k in f.bs))
    other = maxima(d.table(f.mask) for d in b.cs if d is not c)
    print("DD, by U", b.table(f.mask), b.table(Z(ELEVEN), False))
    # At lock four after a Z third lock compare observing Q and not observing it.
    for u, v, s in zip(*np.where(opt > slim)):
        uv = W[6 * u + 2 * v][:2]
        counts = Counter()
        hidden = 0
        for i in range(0, N, 9):
            word, x, t, q = worlds[i]
            if uv != word[:2] or S[s] != x:
                continue
            zs = [join(y[j] >> i & 511 for j in c.idx if details[j][0] == e) for e in c.exits]
            hidden += max(x.bit_count() for x in zs)
            for j in range(9):
                counts[sum((z >> j & 1) << k for k, z in enumerate(zs))] += 1
        assert counts[1] + counts[2] + counts[3] == opt[u, v, s]
        print(
            uv,
            S[s],
            "11-table, full, other, delayed, exclusive443, exclusive444, both, neither",
            *map(
                int,
                [
                    slim[u, v, s],
                    opt[u, v, s],
                    other[u, v, s],
                    hidden,
                    counts[1],
                    counts[2],
                    counts[3],
                    counts[0],
                ],
            ),
        )
        print(
            "all maximizing exits",
            [(d.exits) for d in b.cs if d.table(f.mask)[u, v, s] == opt[u, v, s]],
        )
    return


def main():
    old, y, _ = data()
    coefficients(old, y)
    for e in (70, 122, 334, 359, 428):
        groups = qgroups(y, "legal", e)
        vals = [max((v >> i & 511).bit_count() for v in groups) for i in range(0, N, 9)]
        hi = join(groups)
        print(
            "DDD",
            e,
            "groups",
            len(groups),
            "losing blocks",
            sum(z < (hi >> (j * 9) & 511).bit_count() for j, z in enumerate(vals)),
            "legal",
            sum(vals),
            "exit oracle",
            hi.bit_count(),
        )
    sets = [adjacent_pairs(qgroups(y, m)) for m in ("late", "legal", "exit")]
    assert sets[0] <= sets[1] <= sets[2]
    print("pairs with only Q different", list(map(len, sets)))
    for label, z in [("leak", sets[2] - sets[1]), ("delay", sets[1] - sets[0])]:
        cases = [(worlds[i], worlds[j][-1]) for i, j in sorted(z)]
        print(label, len(z), cases[:4])
        with open("target/" + label, "w") as out:
            for case in cases:
                print(json.dumps(case, separators=(",", ":")), file=out)
    # Individual reachability preserved? Compare all three 55-exit tables.
    support = {e: join(y[j] for j, (x, *_) in enumerate(details) if x == e) for e in short}
    lost = {join(y) & ~join(support[e] for e in m) for m in small}
    assert len(lost) == 1
    z = lost.pop()
    needs = [sum(1 << e for e, mask in support.items() if mask >> j & 1) for j in bits(z)]
    clauses = minimal(needs)
    print(
        "55: missing",
        z.bit_count(),
        "first",
        worlds[next(bits(z))],
        "clauses",
        [list(bits(m)) for m in clauses],
        "repair",
        solve(clauses)[:2],
    )
    with open("target/lost", "w") as out:
        for j, m in zip(bits(z), needs):
            print(json.dumps([worlds[j], list(bits(m))], separators=(",", ":")), file=out)


if __name__ == "__main__":
    main()
