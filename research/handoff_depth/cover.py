"""Exact set covers and pairwise incompatible request certificates."""

from collections import Counter, defaultdict
from functools import lru_cache
import itertools
import json

from source import PIECES, rows


def bits(n):
    while n:
        b = n & -n
        yield b.bit_length() - 1
        n -= b


def union(ms):
    v = 0
    for x in ms:
        v |= x
    return v


def supports(ms):
    # Keep one representative per set of feasible handoffs.
    sets = {}
    for i in bits(union(ms)):
        m = sum(1 << j for j, z in enumerate(ms) if z >> i & 1)
        sets.setdefault(m, i)
    small = []
    for m in sorted(sets, key=lambda z: (z.bit_count(), z)):
        if all(m & v != v for v in small):
            small.append(m)
    return small, sets


@lru_cache(maxsize=20000)
def hit(edges):
    if not edges:
        return ()
    best = None
    for i in bits(edges[0]):
        ans = (i,) + hit(tuple(m for m in edges if not m >> i & 1))
        if best is None or len(ans) < len(best):
            best = ans
        if len(best) == 1:
            break
    return best


@lru_cache(maxsize=20000)
def pack(edges):
    if not edges:
        return ()
    m = edges[0]
    left = (m,) + pack(tuple(v for v in edges if not v & m))
    if all(not v & m for v in edges[1:]):
        return left
    right = pack(edges[1:])
    return max((left, right), key=len)


def solve(ms):
    edges, labels = supports(ms)
    m = tuple(edges)
    cover = hit(m) or (0,)
    packing = tuple(labels[e] for e in pack(m))
    assert union(ms[i] for i in cover) == union(ms)
    assert all(sum(z >> p & 1 for p in packing) <= 1 for z in ms)
    return cover, packing


def read():
    def get(n):
        with open("target/" + n) as f:
            return list(map(json.loads, f))

    table = get("table")
    states = get("states")
    cases = get("cases")
    assert len(states) == len(table) == 17041
    assert len(cases) == 7256
    for j, ((a, r), z) in enumerate(zip(rows(), cases, strict=True)):
        assert z["q"] == int(a["garbage"][6])
        q = z["q"]
        idx = z["ids"]
        assert len(idx) == len(r[-1])
        allowed = 1023 ^ (1 << q)
        for i, (mask, keys) in zip(idx, r[-1], strict=True):
            assert table[i]["d"] & allowed == mask
            assert states[i][-1] == a["pieces"][z["n"]]
        assert r[-1][z["old"]][0] == r[0]
        ps = [PIECES.index(a["pieces"][9])] if z["n"] == 8 else list(range(7))
        yield j, a, z, ps, [table[i] for i in idx]


def matrix(q, ps, boards):
    allowed = 1023 ^ (1 << q)
    out = defaultdict(list)
    for m in boards:
        d = m["d"] & allowed
        dd = zc = cc = immediate = 0
        for p in ps:
            z = m["z"][p] & allowed
            c = m["c"][p] & allowed
            zc |= z << (10 * p)
            cc |= c << (10 * p)
            immediate |= d << (10 * p)
            for x, y in enumerate(m["dd"][p]):
                if x == q:
                    continue
                assert not y >> x & 1 and (not y or (d >> x & 1))
                dd |= y << (p * 100 + 10 * x)
        out["D"].append(d)
        out["DD"].append(dd)
        out["ZD"].append(zc)
        out["CD"].append(cc)
        out["by2"].append(immediate | zc | cc)
        out["streak"].append(dd << 10 | d)
        out["pace"].append(dd << 80 | (immediate | zc | cc) << 10 | d)
        out["all"].append(dd << 150 | cc << 80 | zc << 10 | d)
    return out


def run():
    dist = defaultdict(Counter)
    examples = {}
    gaps = Counter()
    width = Counter()
    nested = Counter()
    total = 0
    with open("target/covers", "w") as f:
        for j, a, z, ps, boards in read():
            q = z["q"]
            if z["visible"] == 8:
                for p in ps:
                    for x in range(10):
                        if x == q:
                            continue
                        ans = [m["dd"][p][x] for m in boards]
                        chain = all(
                            (a0 & r) in (a0, r)
                            for a0, r in itertools.combinations(ans, 2)
                        )
                        nested[chain] += 1
                        assert chain, (j, p, x, ans)
            report = {}
            for p0 in [None] + ps:
                kind = "world" if p0 is None else "fixed"
                targets = matrix(q, ps if p0 is None else [p0], boards)
                cert = {}
                for name, ms in targets.items():
                    cover, packing = solve(ms)
                    k = len(cover)
                    dist[kind, name][k] += 1
                    examples.setdefault(
                        (kind, name, k), (j, p0, a["tag"], cover, packing)
                    )
                    if union(ms) and k != len(packing):
                        gaps[kind, name] += 1
                        if gaps[kind, name] == 1:
                            print(
                                "packing gap",
                                kind,
                                name,
                                j,
                                p0,
                                cover,
                                packing,
                                supports(ms)[0],
                            )
                    if p0 is None:
                        cert[name] = [cover, packing]
                        if name == "DD":
                            total += len(boards)
                            width[len(supports(ms)[0])] += 1
                if p0 is None:
                    report = cert
            print(json.dumps(report, separators=(",", ":")), file=f)
    for k, v in dist.items():
        print(
            *k,
            sorted(v.items()),
            "sum",
            sum(i * j for i, j in v.items()),
            "worst",
            examples[*k, max(v)],
        )
    print("DD minimal requests", sorted(width.items()))
    print("candidates", total, "hidden chain", sorted(nested.items()))
    print("packing gaps", sorted(gaps.items()))


if __name__ == "__main__":
    run()
