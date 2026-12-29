"""Minimal exit menus for the whole equal-to-rounded segment."""

from fractions import Fraction

from rounded import D, N, ALL, mass, data, tree, split, short, bits, ELEVEN
from model import minimal, either, flatten, solve, join, original


def certify(node, price, active=ALL):
    best = 0
    options = []
    for (_, _, c, parts), (reach, es) in zip(node.actions, node.val):
        sub = active & reach
        if not sub or price(sub) < best:
            continue
        if c is None:
            val = price(sub)
            if len(es) == 1:
                terms = (1 << next(iter(es)),)
            else:
                cells = {0: sub}
                for e, support in es.items():
                    rest = {}
                    for key, w in cells.items():
                        if w & support:
                            rest[key | 1 << e] = w & support
                        if w & ~support:
                            rest[key] = w & ~support
                    cells = rest
                assert 0 not in cells
                terms = minimal(cells)
        else:
            z = [certify(c, price, active & block) for block in split(parts, sub)]
            val = sum(v for v, f in z)
            terms = flatten(*(f for v, f in z))
        if val > best:
            best = val
            options = []
        if val == best:
            options.append(terms)
    return best, either(options) if best else ()


def cases():
    name, ts = None, []
    pts = []
    for row in open("target/rounded"):
        a = row.split()
        if a[0] in ("T7", "T8", "Q9"):
            if pts:
                yield name, pts, ts + [Fraction(1)]
            name = a[0]
            ts = [Fraction(0)]
            pts = []
        if a[0] == "switch":
            ts.append(Fraction(a[1]))
        if a[0] == "vertex":
            pts.append(tuple(map(int, a[1:3])))
    yield name, pts, ts + [Fraction(1)]


def main():
    old, y, _ = data()
    all_terms = ()
    for name, pts, ts in cases():
        if name == "T7":
            continue
        root = tree("legal")
        root.reset(y if name == "Q9" else old, short)
        print(name)
        assert len(pts) + 1 == len(ts)
        for (x, v), lo, hi in zip(pts, ts, ts[1:]):
            assert lo < hi
            t = (lo + hi) / 2
            a, b = (t.denominator - t.numerator) * D, t.numerator * N

            def price(m):
                return a * m.bit_count() + b * mass(m)

            val, f = certify(root, price)
            assert val == a * x + b * v
            all_terms = flatten(all_terms, f)
            print(x, v, [list(bits(c)) for c in f])
        for key, price in [("uniform", int.bit_count), ("rounded", mass)]:
            val, f = certify(root, price)
            print(key, val, [list(bits(c)) for c in f])
        # Cross-check the endpoint from the old table after the required repair.
        need = solve(all_terms)[2]
        root.reset(y if name == "Q9" else old, set(bits(need)))
        assert certify(root, mass)[0] == pts[-1][1]
    print("whole segment", solve(all_terms)[:2], list(bits(solve(all_terms)[2])))
    keep = join(1 << e for e in ELEVEN | {444})
    print("repair", list(bits(solve(all_terms)[2] & ~keep)))
    print("joint319", solve(flatten(original(), all_terms))[:2])


if __name__ == "__main__":
    main()
