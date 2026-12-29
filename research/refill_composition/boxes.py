"""Local requests. One coordinate is (UV,S), represented by two masks over T."""

from worlds import B, S, join, maximal, p, short, value


def subset(m, a):
    return m & a == m


def local(bs, u, k, keep):
    # After D the lock-2 choice is common for this U. S,V visible for lock 3.
    # After Z the lock-2 choice can vary with S,T but precedes V.
    q = next(iter(bs))
    if p[q][0][1]:
        return {
            b: tuple(
                maximal(join(value(e, i, s, k) for e in es if e in keep) for es in cs.values())
                for i in range(3 * u, 3 * u + 3)
                for s in S
            )
            for b, cs in bs.items()
        }
    # The Z case is handled elsewhere for restricted subsets.
    assert keep == short.keys()
    ret = []
    for s, t in B:
        profiles = maximal(
            join(
                ((join(value(e, i, s, k) for es in cs.values() for e in es) >> t) & 1025)
                << (2 * (i % 3))
                for i in range(3 * u, 3 * u + 3)
            )
            for cs in bs.values()
        )
        assert len(profiles) == 1
        ret.append(profiles[0])
    return {
        q: tuple(
            (join(((z >> (2 * j)) & 1025) << t for z, (r, t) in zip(ret, B) if s == r),)
            for j in range(3)
            for s in S
        )
    }


def within(x, y):
    return all(all(any(subset(m, n) for n in b) for m in a) for a, b in zip(x, y, strict=True))


def private(x, rivals):
    # find a choice of one maximal mask per coordinate escaping all rival boxes
    before = {(1 << len(rivals)) - 1: ()}
    for j, X in enumerate(x):
        todo = {}
        for m in X:
            ok = sum(1 << r for r, y in enumerate(rivals) if any(subset(m, n) for n in y[j]))
            for left, w in before.items():
                todo.setdefault(left & ok, w + (m,))
        before = {}
        for left in sorted(todo, key=int.bit_count):
            if not any(subset(q, left) for q in before):
                before[left] = todo[left]
    return before.get(0)
