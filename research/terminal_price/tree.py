"""Exact chance/max tree. A target at S may choose any physical completion."""

from array import array
import itertools
import json
import numpy as np

WORDS = ["".join(s) for s in itertools.permutations("JOSZ", 3)]
TYPES = "IJLOSTZ"


def pieces():
    with open("target/data") as f:
        return list(map(json.loads, f))


def raw(data):
    # A record is an achievable (history,world,T time,terminal id).
    caps = {}
    terminals = {}
    links = array("i")
    ix = []
    with open("target/table") as f, open("target/warm") as old:
        for j, ((e, s, path, _), line, z) in enumerate(zip(data, f, old, strict=True)):
            i, items = json.loads(line)
            k, e0, s0, masks = json.loads(z)
            assert i == k == j and (e, s) == (e0, s0)
            start = (s.bit_length() - 1) * 100
            check = [[0] * 3 for _ in range(24)]
            for w, m, t, n, g, h, b in items:
                a = int(m, 16)
                assert a and 6 <= t < n <= 9 and 3 <= g <= 9
                assert (sum(x.bit_count() for x in b) + 5 - 4 * n) % 10 == 0
                check[w][t - 6] |= a
                c = caps.setdefault(tuple(b), len(caps))
                v = terminals.setdefault((c, g, TYPES.index(h), n), len(terminals))
                while a:
                    bit = a & -a
                    a ^= bit
                    tq = bit.bit_length() - 1
                    assert tq // 10 != tq % 10 and tq // 10 != s.bit_length() - 1
                    links.extend((j, w * 1000 + start + tq, t, v))
            assert check == [[int(z, 16) for z in m] for m in masks]
            ix.append(len(links) // 4)
    return (
        list(caps),
        np.array(list(terminals), np.int32),
        np.frombuffer(links, np.int32).reshape(-1, 4),
        ix,
    )


def unique(v):
    x, r = np.unique(v, return_inverse=True)
    return x, r.reshape(-1).astype(np.int32)


def arrays(data, records):
    codes = records[:, 0].astype(np.int64) * 24000 + records[:, 1]
    pair, inv = unique(codes)
    j, i = pair // 24000, pair % 24000
    assert len(j) == 312936
    assert all(len(p) in (5, 6) for _, _, p, _ in data)
    return j, i, inv


def f(i):
    return np.where((i == 0) | (i == 9), 16, 34)


def q(i):
    return np.where((i == 0) | (i == 9), 1, 2)


def chance(m, into, size):
    z = np.zeros(size, dtype=np.int64)
    np.add.at(z, into, m)
    return z


def maximize(val, ix, n):
    top = np.zeros(n, dtype=np.int64)
    np.maximum.at(top, ix, val)
    return top


def firstbest(val, ix, top):
    best = np.full(len(top), len(ix), dtype=np.int64)
    ok = np.flatnonzero(val == top[ix])
    np.minimum.at(best, ix[ok], ok)
    assert (best < len(ix)).all()
    return best


class Tree:
    def __init__(self, data, j, i, see_x=False):
        prefixes = [{} for _ in range(6)]
        refs = []
        for e, s, path, _ in data:
            prefix = ()
            d = 0
            codes = []
            for k in range(6):
                step = path[k] if k < len(path) else None
                if step:
                    d += int(step[1])
                    h = d + step[3] - 4
                    prefix += ((step[0], step[1], tuple(step[2]), step[3], step[4]),)
                else:
                    assert d == 5
                    prefix += (None,)
                codes.append(
                    (
                        prefixes[k].setdefault(prefix, len(prefixes[k])),
                        min(h, 4 if see_x else 3),
                    )
                )
            assert d == 5 and codes[-1][1] == (4 if see_x else 3)
            refs.append(codes)
        self.steps = [p[0] for p in prefixes[0]]
        refs = np.array(refs, dtype=np.int64)
        if see_x:
            x = np.tile(np.arange(9), len(j))
            i = np.repeat(i, 9)
            j = np.repeat(j, 9)
            x += x >= (i % 10)
            self.x = x
        self.i = i
        self.j = j
        self.w = f(i // 100 % 10) * f(i // 10 % 10) * q(i % 10)
        if see_x:
            self.w = self.w * f(i % 10) * q(x) // q(i % 10)
        self.levels = []
        node = np.zeros(len(i), np.int32)
        nodes = 1
        for k in range(6):
            ref, h = refs[j, k].T
            assert (h >= 0).all()
            # Action before the new observation, deterministic prefix included.
            act, a = unique(ref * nodes + node)
            parent = (act % nodes).astype(np.int32)
            if k == 0:
                self.steps = [self.steps[v] for v in act]
            word = (i // 1000) // [6, 2, 1][min(k, 2)]
            obs = word * 10000
            for slot in range(3):
                obs += np.where(
                    h > slot, (i // (10 ** (2 - slot)) % 10 + 1) * 11 ** (2 - slot), 0
                )
            # Word block size 10000 exceeds all three hole digits.
            if see_x:
                obs = obs * 11 + np.where(h > 3, x + 1, 0)
            assert obs.max() < 3000000
            block, node = unique(a.astype(np.int64) * 3000000 + obs)
            source = (block // 3000000).astype(np.int32)
            self.levels.append((source, parent, nodes))
            nodes = len(block)
        assert len(np.unique(node)) == len(i) == nodes
        self.order = node

    def evaluate(self, v, trace=False):
        at = np.empty(len(v), np.int64)
        at[self.order] = v
        choices = []
        for edge, parent, n in self.levels[::-1]:
            now = chance(at, edge, len(parent))
            at = maximize(now, parent, n)
            if trace:
                choices.append(firstbest(now, parent, at))
        if trace:
            self.policy = choices[::-1]
        return now

    def selected(self, first):
        active = np.array([True])
        for k, (edge, parent, n) in enumerate(self.levels):
            keep = np.zeros(len(parent), bool)
            keep[[first] if k == 0 else self.policy[k][active]] = True
            active = keep[edge]
        ix = np.flatnonzero(active[self.order])
        code = self.i[ix] * 10 + (self.x[ix] if hasattr(self, "x") else 0)
        assert len(np.unique(code)) == len(ix)
        return ix


def inputs():
    data = pieces()
    caps, terminals, links, j, i, rev = [
        np.load("target/" + n + ".npy", mmap_mode="r")
        for n in ("caps", "states", "links", "j", "i", "rev")
    ]
    return data, caps, terminals, links, j, i, rev


def build():
    data = pieces()
    caps, terminals, links, ix = raw(data)
    j, i, rev = arrays(data, links)
    b = np.zeros((len(caps), 10), np.uint16)
    for k, v in enumerate(caps):
        b[k, : len(v)] = v
    for n, v in zip(
        ("caps", "states", "links", "j", "i", "rev"),
        (b, terminals, links, j, i, rev),
        strict=True,
    ):
        np.save("target/" + n + ".npy", v)


if __name__ == "__main__":
    import sys

    if "cached" not in sys.argv:
        build()
    data, caps, states, links, j, i, rev = inputs()
    print(
        "rows,caps,states,links,atoms",
        len(data),
        len(caps),
        len(states),
        len(links),
        len(j),
        flush=True,
    )
    print("times", np.unique(states[:, 3], return_counts=True))
    t = Tree(data, j, i)
    for k in ("uniform", "rounded"):
        v = np.ones_like(i) if k == "uniform" else t.w
        print(k, t.evaluate(v).tolist())
    print(t.steps)
    print([len(e) for e, p, n in t.levels])
    print([len(p) for e, p, n in t.levels])
