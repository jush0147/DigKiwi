"""Exact information tree on the published S histories, with either T or Q scoring."""

import json
import sys
from collections import defaultdict
from functools import cache
from itertools import permutations

sys.path.insert(0, "../refill_composition")
from cover import either, flatten, minimal, solve
from frontier import optima, original
from worlds import S, U, bits, details, join, prev, short

W = ["".join(q) for q in permutations(U, 3)]
H = [(s, t, q) for s in S for t in range(10) if t != s for q in range(10) if q != t]
worlds = [(w, *h) for w in W for h in H]
N = len(worlds)
ALL = (1 << N) - 1
ELEVEN = prev | {418, 443}
cnf = tuple(
    sum(1 << e for e in z)
    for z in json.load(open("../refill_composition/evidence/requirements.json"))
)
small = list(optima(cnf))


def t_support(j):
    e, s, path, ww, r = details[j]
    off = S.index(s.bit_length() - 1) * 81
    x = 0
    for k in range(24):
        for t in bits(ww[k // 2][0] & ~s):
            x |= 511 << (off + 9 * (t - int(t > s.bit_length() - 1)) + 729 * k)
    return x


def convert(j, row):
    e, s, _, _, _ = details[j]
    i, a, b, m = row
    assert (i, a, b, len(m)) == (j, e, s, 24)
    off = S.index(s.bit_length() - 1) * 81
    z = [0, 0, 0]
    for k, trip in enumerate(m):
        for level, v in enumerate(trip):
            mask = int(v, 16)
            for t in range(10):
                y = mask >> (10 * t) & 1023
                assert y >> t & 1 == 0
                if not y:
                    continue
                assert 1 << t != s
                dense = (y & ((1 << t) - 1)) | ((y >> (t + 1)) << t)
                z[level] |= dense << (off + 9 * (t - int(t > s.bit_length() - 1)) + 729 * k)
    return z


def data():
    old = [t_support(j) for j in range(len(details))]
    by_time = [[] for _ in range(3)]
    extended = []
    for j, row in enumerate(map(json.loads, open("target/warm"))):
        z = convert(j, row)
        assert not join(z) & ~old[j]
        extended.append(join(z))
        for level, v in enumerate(z):
            by_time[level].append(v)
    assert len(extended) == len(old)
    return old, extended, by_time


@cache
def partitions(a, h):
    ids = defaultdict(int)
    for i, (w, s, t, q) in enumerate(worlds):
        ids[w[:a], (s, t, q)[:h]] |= 1 << i
    return [ids[w[:a], (s, t, q)[:h]] for w, s, t, q in worlds]


def split(parts, sub):
    while sub:
        block = parts[(sub & -sub).bit_length() - 1]
        yield block
        sub &= ~block


class Node:
    def __init__(self, idx, mode="legal", depth=0):
        self.idx = idx
        self.depth = depth
        self.actions = []
        groups = defaultdict(list)
        for j in idx:
            groups[details[j][2][depth]].append(j)
        for step, jj in groups.items():
            n = depth + 1
            history = details[jj[0]][2][:n]
            d = sum(s[1] for s in history)
            a = min(3, n)
            h = min(3, d + step[3] - 4)
            assert 0 <= h <= 3
            if mode == "exit" and d >= 3:
                h = 3
            if mode == "afterS" and d < 5:
                h = min(2, h)
            if mode == "lateW" and n < 4:
                a = min(2, a)
            if mode == "lateQ" and n < 4:
                h = min(2, h)
            if mode == "blindQ" and n < 3:
                h = min(2, h)
            if mode == "earlyW" and n >= 2:
                a = 3
            if mode == "alwaysQ" and n >= 1:
                h = 3 if h >= 2 else h
            if mode == "both":
                if n >= 2:
                    a = 3
                if d >= 3:
                    h = 3
            full = (a, h) == (3, 3)
            if full:
                self.actions.append((step, jj, None, None))
            else:
                self.actions.append((step, jj, Node(jj, mode, n), partitions(a, h)))

    def reset(self, Z, keep, allow=None):
        self.val = []
        self.union = 0
        for step, jj, c, part in self.actions:
            es = defaultdict(int)
            if c is None:
                for j in jj:
                    e = details[j][0]
                    if e in keep and (allow is None or j in allow):
                        es[e] |= Z[j]
                reach = join(es.values())
            else:
                c.reset(Z, keep, allow)
                reach = c.union
            self.val.append((reach, es))
            self.union |= reach

    def score(self, q=ALL, record=False, policy=None):
        if not q & self.union:
            return 0, ()
        best = 0
        opts = []
        best_index = None
        for k, ((a, jj, c, parts), (reach, es)) in enumerate(zip(self.actions, self.val)):
            sub = q & reach
            if not sub or sub.bit_count() < best:
                continue
            if c is None:
                value = sub.bit_count()
                f = ()
                if record:
                    if len(es) == 1:
                        f = (1 << next(iter(es)),)
                    else:
                        cells = {0: sub}
                        for e, hits in es.items():
                            nxt = {}
                            for v, w in cells.items():
                                if w & hits:
                                    nxt[v | (1 << e)] = w & hits
                                if w & ~hits:
                                    nxt[v] = w & ~hits
                            cells = nxt
                        assert 0 not in cells
                        f = minimal(cells)
            else:
                ret = [c.score(block & q, record, policy) for block in split(parts, sub)]
                value = sum(x for x, _ in ret)
                if record:
                    f = flatten(*(g for _, g in ret))
            if value > best:
                best = value
                best_index = k
                opts = []
            if value == best and record:
                opts.append(f)
        if policy is not None and best:
            policy[self, q] = best_index
        return best, either(opts) if record and best else ()

    def replay(self, q, policy):
        if not q & self.union:
            return
        k = policy[self, q]
        step, jj, c, parts = self.actions[k]
        reach, _ = self.val[k]
        if c is None:
            todo = q
            for j in jj:
                if details[j][0] in self.keep and self.Z[j] & todo:
                    yield j, self.Z[j] & todo
                    todo &= ~self.Z[j]
        else:
            for block in split(parts, q & reach):
                yield from c.replay(block & q, policy)

    def leaves(self, z, keep):
        self.Z = z
        self.keep = keep
        for step, jj, c, parts in self.actions:
            if c is not None:
                c.leaves(z, keep)


@cache
def tree(mode):
    return Node(list(range(len(details))), mode)


def score(Z, mode="legal", keep=None, record=False, allow=None, q=ALL):
    root = tree(mode)
    root.reset(Z, short if keep is None else keep, allow)
    return root.score(q, record)


def policy(Z, mode="legal", keep=short):
    t = tree(mode)
    t.reset(Z, keep)
    out = {}
    v, _ = t.score(ALL, policy=out)
    t.leaves(Z, keep)
    a = list(t.replay(ALL, out))
    assert sum(m.bit_count() for j, m in a) == v == join(m for j, m in a).bit_count()
    return a


if __name__ == "__main__":
    old, Z, times = data()
    for y in (old, Z):
        print("oracle", join(y).bit_count())
        for mode in (
            "legal",
            "exit",
            "lateW",
            "lateQ",
            "blindQ",
            "afterS",
            "earlyW",
            "alwaysQ",
            "both",
        ):
            print(mode, score(y, mode)[0])
        actual = policy(y)
        print("policy", len(actual), sorted(set(details[j][0] for j, m in actual)))
        val, f = score(y, record=True)
        z = solve(f)
        print("optimal", val, "clauses", len(f), "fewest", z[:2], list(bits(z[2])))
        for name, keep in [
            ("9", prev),
            ("11", ELEVEN),
            *[(f"55-{i}", k) for i, k in enumerate(small)],
        ]:
            print(name, score(y, keep=keep)[0])
        for name, g in [("319", original()), ("328", cnf)]:
            res = solve(flatten(f, g))
            print("joint", name, res[:2], list(bits(res[2] & ~solve(g)[2])))
    for i, y in enumerate(times):
        print("T lock", 6 + i, score(y)[0])
    print("T by 7", score([a | b for a, b in zip(*times[:2])])[0])
