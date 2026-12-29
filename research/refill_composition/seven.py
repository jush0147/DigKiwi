"""Post-publication sensitivity to the deadline in #321. Fixed R=2."""

from collections import Counter, defaultdict
from multiprocessing import Pool

from cover import flatten, solve
from direct import original, profile, uniform, win
from frontier import frontier, optima
from native_check import batch, static
from worlds import A, U, allw, bits, details, join, prev, short


def seven(pool):
    # At lock six after S we need an immediate T. Only 16 lock-five finishes need new work.
    table = dict(win[2])
    early = [
        (e, next(bits(m)), pat[-1]) for e, m, pat, _, _ in details if len(pat) == 5
    ]
    assert len(early) == 16
    todo = defaultdict(list)
    for e, s, (_, _, b, g, h) in early:
        assert g == 3
        for t in range(10):
            if t == s:
                continue
            for p, left in {(h, "I"), ("I", h)}:
                todo[b, g, t, p].append((e, s, left))
    last = defaultdict(set)
    seen = set()

    def run(req):
        keys = sorted(req)
        for block in pool.imap(
            batch, (keys[i : i + 48] for i in range(0, len(keys), 48))
        ):
            yield from block

    for key, locks in run(todo):
        b, g, t, p = key
        for d, v in locks:
            if d:
                for e, s, h in todo[key]:
                    for u in U:
                        seen.add((e, s, t, u))
                continue
            ng = (
                9 if sum(map(int.bit_count, v)) == sum(map(int.bit_count, b)) + 4 else g
            )
            for e, s, h in todo[key]:
                for u in U:
                    for piece in {h, u}:
                        if static(list(v), t, piece):
                            last[v, ng, t, piece].add((e, s, t, u))
    for key, locks in run(last):
        if any(d for d, v in locks):
            seen.update(last[key])
    print("native additional", len(early), len(todo), len(last))
    for j, (word, s, t) in enumerate(allw):
        for e in {a[0] for a in early}:
            if (e, s, t, word[0]) in seen:
                table[e] |= 1 << j
    # V has no effect. Each (U,S,T) occurs three times.
    block = (1 << 81) - 1
    for e in short:
        assert win[2][e] & ~table[e] == table[e] & ~win[0][e] == 0
        for u in range(4):
            assert (
                len({(table[e] >> (81 * (3 * u + v))) & block for v in range(3)}) == 1
            )
    return table


def fixed_dd(k):
    locks = A[399][417]
    print("third lock on the DD branch, mode", k)
    for mask in range(8):
        part = defaultdict(int)
        for i, (w, s, t) in enumerate(allw):
            obs = tuple(
                signal for j, signal in enumerate([w[0], w[1], s]) if mask >> j & 1
            )
            part[obs] |= 1 << i
        ans = 0
        shifts = []
        for obs, q in part.items():
            scores = {
                c: (join(win[k][e] for e in es) & q).bit_count()
                for c, es in locks.items()
            }
            z = max(scores.values())
            ans += z
            if z > scores[428]:
                shifts.append(
                    (obs, [c for c in scores if scores[c] == z], z - scores[428])
                )
        print(
            "".join(ch for j, ch in enumerate("UVS") if mask >> j & 1) or "-",
            ans,
            shifts,
        )


if __name__ == "__main__":
    with Pool(3) as pool:
        win.append(seven(pool))
    f = original()
    u = uniform(4)
    z = solve(flatten(f, u))
    print("both", z[:2], list(bits(z[2])))
    print("24 tables", sorted(Counter(profile(4, q) for q in optima(f)).items()))
    print("joint full and old", frontier(4), frontier(4, prev))
    for k in (4, 0):
        fixed_dd(k)
    print(
        "new cells vs immediate",
        sum((win[4][e] & ~win[2][e]).bit_count() for e in short),
    )
    for k in [3, 0, 1]:
        n = 0
        for j, (w, s, t) in enumerate(allw):
            e = 428 if s != 5 or w[0] == "J" else 443 if w[0] == "O" else 418
            n += win[k][e] >> j & 1
        print("simple U,S policy", k, n)
