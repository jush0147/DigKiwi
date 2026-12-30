"""Exact supported tradeoffs for Q by nine vs digging X immediately afterwards."""

import numpy as np
from tree import pieces, Tree
from fractions import Fraction


def solve(t, live, price, hit, total):
    # Without early X, sum over its possible values *after* optimizing
    # the physical completion at S, which always observes X.
    a = price if live else price.reshape(-1, 9).sum(axis=1)
    b = price * hit if live else (price * hit).reshape(-1, 9).sum(axis=1)

    def oracle(u, v, detail=False):
        assert u >= 1 and v >= 1 and (int(u) + int(v)) * total < 2**63
        z = t.evaluate(u * a + v * b, True)
        k = int(np.argmax(z))

        def take(idx):
            p = t.selected(idx)
            pt = (int(a[p].sum()), int(b[p].sum()))
            assert pt[0] * u + pt[1] * v == z[idx]
            return pt

        if detail:
            print("roots", u, v, [take(k) for k in range(len(z))], flush=True)
        return take(k), k

    left, kl = oracle(total + 1, 1, True)
    r, kr = oracle(1, total + 1, True)
    print("equal price", oracle(1, 1), flush=True)

    def hull(p, q):
        if p[:2] == q[:2]:
            return [p]
        u = q[1] - p[1]
        v = p[0] - q[0]
        point, k = oracle(u, v)
        delta = (point[0] - p[0]) * u + (point[1] - p[1]) * v
        assert delta >= 0
        if not delta:
            return [p, q]
        m = (*point, k)
        return hull(p, m)[:-1] + hull(m, q)

    points = hull((*left, kl), (*r, kr))
    # A queried policy may lie on a straight segment.
    keep = []
    for p in points:
        while len(keep) > 1:
            s, m = keep[-2:]
            if (s[0] - m[0]) * (p[1] - m[1]) != (m[0] - p[0]) * (m[1] - s[1]):
                break
            keep.pop()
        keep.append(p)
    print("vertices", len(keep), keep)
    slopes = [Fraction(s[0] - m[0], m[1] - s[1]) for s, m in zip(keep, keep[1:])]
    assert all(x < y for x, y in zip(slopes, slopes[1:]))
    print("extra price", list(map(str, slopes)), flush=True)


def tree_data():
    j, i, d = [np.load("target/" + s + ".npy") for s in ("j", "i", "d")]
    data = pieces()
    t = Tree(data, j, i, True)
    possible = (np.repeat(d, 9) >> t.x) & 1
    assert (t.w % 8 == 0).all()
    assert possible.sum() == 557528
    return t, possible, Tree(data, j, i)


if __name__ == "__main__":
    t, d, small = tree_data()
    for model, s, tot in [
        ("uniform", np.ones_like(t.i), 17496 * 9),
        ("rounded", t.w // 8, 28409856 * 272 // 8),
    ]:
        for live in (False, True):
            print(model, tot, "early X", live, flush=True)
            solve(t if live else small, live, s, d, tot)
