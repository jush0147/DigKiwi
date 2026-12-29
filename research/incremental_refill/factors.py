"""Aggregate 17496-world continuations by actual observations before lock 3.
A price bit means all T,Q entries belonging to that exit have been computed.
"""

from functools import cache

import numpy as np

from model import bits, details, join, short, tree, worlds


def dense(mask):
    a = np.unpackbits(
        np.frombuffer(mask.to_bytes(len(worlds) // 8, "little"), dtype=np.uint8), bitorder="little"
    )
    return a.reshape(4, 3, 2, 9, 9, 9)


def maxima(xs):
    return np.maximum.reduce(list(xs))


def Z(n):
    return sum(1 << e for e in n)


def sets(mask):
    sub = mask
    while True:
        yield sub
        if not sub:
            break
        sub = (sub - 1) & mask


def delayed(jj, values):
    # DDD. No signal except Q is still unresolved. Use a direct grouping by
    # lock 4 outcomes. If C, compare fifth locks before revealing Q.
    z = {}
    for j in jj:
        h = details[j][2]
        r = h[3][3] + sum(x[1] for x in h[:4])
        key = h[3] if r >= 7 else tuple(h[3:5])
        assert r >= 7 or h[4][1]
        z[key] = z.get(key, 0) | values[j]
    return maxima(dense(m).sum(axis=5, dtype=np.int16) for m in z.values()).sum(
        axis=(2, 4), dtype=np.int16
    )


class Third:
    def __init__(self, idx, dd, hidden, old, y):
        self.exits = sorted({details[j][0] for j in idx})
        self.mask = Z(self.exits)
        self.dd = dd
        self.idx = idx
        self.hidden = hidden
        self.exact = {}
        self.low = {}
        for mask in sets(self.mask):
            if hidden:
                assert dd and len(self.exits) == 1
                up = delayed(idx, y if mask else old)
                down = up if mask else np.zeros_like(up)
            else:
                m = join(y[j] for j in idx if (mask >> details[j][0]) & 1)
                extra = join(old[j] for j in idx if not (mask >> details[j][0]) & 1)
                axis = (2, 4, 5) if dd else (2,)
                up = dense(m | extra).sum(axis=axis, dtype=np.int16)
                down = dense(m).sum(axis=axis, dtype=np.int16)
            self.exact[mask] = up
            self.low[mask] = down

    def table(self, chosen, upper=True):
        return (self.exact if upper else self.low)[chosen & self.mask]


class Second:
    def __init__(self, node, d1, d2, old, y):
        self.cs = [
            Third(idx, d1 and d2, child is not None, old, y) for _, idx, child, _ in node.actions
        ]
        self.id = min(e for c in self.cs for e in c.exits)
        self.d1 = d1
        self.mask = join(c.mask for c in self.cs)
        assert sum(c.mask.bit_count() for c in self.cs) == self.mask.bit_count()

    @cache
    def table(self, chosen, upper=True):
        z = maxima(c.table(chosen, upper) for c in self.cs)
        return z.reshape(4, -1).sum(1) if self.d1 else z.sum(1)


class First:
    def __init__(self, node, d1, old, y):
        self.bs = [Second(c, d1, act[1], old, y) for act, jj, c, _ in node.actions]
        self.mask = join(b.mask for b in self.bs)
        self.id = min(b.id for b in self.bs)
        assert sum(b.mask.bit_count() for b in self.bs) == self.mask.bit_count()

    def val(self, chosen, upper=True):
        return int(maxima(b.table(chosen & b.mask, upper) for b in self.bs).sum())

    def cost(self, goal):
        need = 0
        for e in bits(self.mask):
            if self.val(self.mask ^ (1 << e)) > goal:
                need |= 1 << e
        return need


def compile_all(old, y):
    a = [First(c, act[1], old, y) for act, jj, c, _ in tree("legal").actions]
    assert sum(x.mask for x in a) == join(x.mask for x in a) == Z(short)
    return a


def priced(a, chosen, upper=True):
    return max(x.val(chosen, upper) for x in a)
