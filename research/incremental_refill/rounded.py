"""Post-publication comparison with #329 and #336 at fixed R=2."""

from fractions import Fraction
from functools import cache

from model import (
    ALL,
    N,
    ELEVEN,
    bits,
    data,
    details,
    join,
    prev,
    short,
    small,
    split,
    tree,
    worlds,
)


def q(x):
    return 1 if x in (0, 9) else 2


def f(x):
    return (272 * q(x)) // (18 - q(x))


weights = {}
for i, (word, s, t, r) in enumerate(worlds):
    m = f(s) * f(t) * q(r)
    assert Fraction(m, 16 * 272**2) == Fraction(
        q(s) * q(t) * q(r), 16 * (18 - q(s)) * (18 - q(t))
    )
    weights[m] = weights.get(m, 0) | 1 << i


@cache
def mass(z):
    return sum(w * (z & m).bit_count() for w, m in weights.items())


D = mass(ALL)
assert D == 24 * 16 * 272**2


def choose(node, price, active=ALL, ban=None):
    # Success sets in different observation blocks are disjoint.
    # Return the selected support and the root action's local index.
    best = (0, None)
    value = None
    for k, ((step, jj, c, parts), (reach, _)) in enumerate(zip(node.actions, node.val)):
        sub = reach & active
        if k == ban or not sub or (value is not None and price(sub) <= value):
            continue
        if c is not None:
            sub = join(
                choose(c, price, block & active)[0] for block in split(parts, sub)
            )
        z = price(sub)
        if value is None or z > value:
            value = z
            best = (sub, k)
    return best


def frontier(root):
    # Convex upper boundary, with counts on x and integer kernel mass on y.
    def point(a, b):
        def price(m):
            return a * m.bit_count() + b * mass(m), mass(m), m.bit_count()

        z, k = choose(root, price)
        return z.bit_count(), mass(z), k, z

    def between(p, r):
        if p[:2] == r[:2]:
            return [p]
        a, b = r[1] - p[1], p[0] - r[0]
        assert min(a, b) > 0
        s = point(a, b)
        if a * s[0] + b * s[1] == a * p[0] + b * p[1]:
            return [p, r]
        assert p[0] > s[0] > r[0]
        return between(p, s)[:-1] + between(s, r)

    return between(point(1, 0), point(0, 1))


def contrast(root, p, k):
    # Largest spread around rounded probabilities for this single fixed policy
    # versus every policy using a different first action.
    rival, _ = choose(root, lambda m: mass(m & ~p), ban=k)
    if not rival & ~p:
        return "infinite"
    while True:
        a = mass(p & ~rival)
        b = mass(rival & ~p)

        def price(m):
            return a * mass(m & ~p) + b * mass(m & p)

        alternative, other = choose(root, price, ban=k)
        assert price(alternative) >= b * mass(p)
        if price(alternative) == b * mass(p):
            return str(Fraction(a, b)), a, b
        assert mass(alternative & ~p) > 0
        rival = alternative


def main():
    print("total", N, D)
    old, y, _ = data()
    fast = []
    for j, (e, m, h, ww, r) in enumerate(details):
        s = m.bit_length() - 1
        z = 0
        for k in range(24):
            for t in bits(ww[k // 2][2] & ~m):
                off = 729 * k + 81 * (s - (s > 2)) + 9 * (t - (t > s))
                z |= 511 << off
        assert z & ~old[j] == 0
        fast.append(z)
    for name, Y in [("T7", fast), ("T8", old), ("Q9", y)]:
        root = tree("legal")
        root.reset(Y, short)
        pts = frontier(root)
        print(name, len(pts))
        for j, (x, v, k, p) in enumerate(pts):
            if j:
                xx, vv = pts[j - 1][:2]
                a, b = (xx - x) * D, (v - vv) * N
                print("switch", Fraction(a, a + b))
            print("vertex", x, v, "first", k, root.actions[k][0])
        for label, price in [("uniform", int.bit_count), ("rounded", mass)]:
            scores = []
            for k, ((step, jj, c, parts), (reach, _)) in enumerate(
                zip(root.actions, root.val)
            ):
                z = join(choose(c, price, block)[0] for block in split(parts, reach))
                scores.append(price(z))
            print(label, scores)
            assert max(scores) == (pts[0][0] if label == "uniform" else pts[-1][1])
        print("fixed", contrast(root, pts[-1][3], pts[-1][2]))
        for label, keep in [
            ("9", prev),
            ("11", ELEVEN),
            ("12", ELEVEN | {444}),
            ("4", {418, 428, 443, 444}),
            *[(f"55-{i}", k) for i, k in enumerate(small)],
        ]:
            root.reset(Y, keep)
            print("restricted", label, mass(choose(root, mass)[0]))
        if name == "T7":
            assert (pts[0][0], pts[0][1], pts[-1][0], pts[-1][1]) == (
                154 * 54,
                7848 * 1632,
                144 * 54,
                8248 * 1632,
            )
        if name == "Q9":
            for mode in ["blindQ", "lateQ", "afterS", "exit", "lateW"]:
                r = tree(mode)
                r.reset(Y, short)
                print(mode, mass(choose(r, mass)[0]))


if __name__ == "__main__":
    main()
