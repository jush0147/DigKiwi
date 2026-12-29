"""Rebuild a numeric decision tree from physical histories and the observation rule.
No box decompositions, private-coordinate assumptions or dominance pruning.
"""

import json
from collections import Counter, defaultdict
from functools import cache

from cover import either, flatten, minimal, solve
from worlds import S, allw, bits, details, join, maximal, p, prev, short

N = len(allw)
ALL = (1 << N) - 1


def unpack(k):
    # Construct world masks directly from each physical S finish.
    y = defaultdict(int)
    for e, m, path, ww, r in details:
        for i, row in enumerate(ww):
            z = [row[0], row[int(bool(r))], row[2], 1023][k]
            for s in bits(m):
                tmask = z & ((1 << s) - 1) | (z >> (s + 1)) << s
                y[e] |= tmask << (81 * i + 9 * S.index(s))
    return y


@cache
def split(n, h):
    groups = defaultdict(int)
    for i, (w, s, t) in enumerate(allw):
        groups[w[:n], (2, s, t)[:h]] |= 1 << i
    return tuple(groups.values())


class Node:
    def __init__(self, E, depth=0):
        self.E = tuple(E)
        self.children = []
        groups = defaultdict(list)
        for e in E:
            groups[p[e][depth]].append(e)
        # Fold the subtree only if the chosen action would reveal the full world.
        self.free = []
        for a, es in groups.items():
            q = p[es[0]][: depth + 1]
            h = sum(d for _, d, *_ in q) + a[3] - 3
            if len(q) >= 2 and h >= 3:
                self.free.append(tuple(es))
            else:
                assert all(len(p[e]) > len(q) for e in es)
                self.children.append((Node(es, depth + 1), split(len(q), h)))
        if not self.children:
            assert set().union(*self.free) == set(E)
        self.open = tuple(self.free)

    def reset(self, win):
        self.win = win
        self.any = join(win[e] for e in self.E)
        self.free = [(join(win[e] for e in es), es) for es in self.open]
        for child, _ in self.children:
            child.reset(win)

    def can(self, q):
        if any(not q & ~m for m, es in self.free):
            return True
        if q & ~self.any:
            return False
        return any(
            not q & ~c.any and all(c.can(q & x) for x in parts if q & x)
            for c, parts in self.children
        )

    def score(self, q, record=False):
        # Win a world if and only if some retained exit on the chosen branch serves it.
        ans = 0
        opts = []
        for m, es in self.free:
            v = q & m
            if v.bit_count() > ans:
                ans = v.bit_count()
                opts = []
            if record and v and v.bit_count() == ans:
                opts.append(
                    minimal(sum(1 << e for e in es if self.win[e] >> i & 1) for i in bits(v))
                )
        for c, parts in self.children:
            if (q & c.any).bit_count() < ans:
                continue
            r = [c.score(q & x, record) for x in parts if q & x & c.any]
            a = sum(x for x, _ in r)
            if a > ans:
                ans = a
                opts = []
            if a == ans and record:
                opts.append(flatten(*(f for _, f in r)))
        return ans, either(opts) if record and ans else ()


root = Node(short)
win = [unpack(k) for k in range(4)]


def cert(k):
    return [q for q in map(json.loads, open("target/cert" + str(k)))]


def request(u, w):
    z = 0
    for j, m in enumerate(w):
        assert m < 1024 or m & 1023 == 0  # Called only with single-objective certificates.
        s = S[j % 9]
        for t in bits(m & 1023 if m < 1024 else m >> 10):
            z |= 1 << (243 * u + 81 * (j // 9) + 9 * (j % 9) + t - (t > s))
    return z


def check(k):
    # Only the long-only and short-only columns are needed as lower bounds.
    a = cert(k + 4 if k != 3 else k)
    f = minimal(sum(1 << e for e in z[0]) for z in a)
    assert f == minimal(sum(1 << e for e in z[0]) for z in cert(k))
    n = Counter()
    with open("target/small" + str(k), "w") as out:
        for clause, _, u, x, v, y in a:
            q = request(u, x) | request(v, y)
            root.reset(win[k])
            assert root.can(q)
            root.reset({e: 0 if e in clause else win[k][e] for e in short})
            assert not root.can(q)
            # Greedy shrinking. Failure of the reduced tree is monotone.
            original = q
            # Three deterministic orders chosen during exploration, not an optimality claim.
            for order in (
                list(bits(original)),
                list(reversed(list(bits(original)))),
                sorted(bits(original), key=lambda i: i % 14),
            ):
                candidate = original
                for i in order:
                    if not root.can(candidate ^ (1 << i)):
                        candidate ^= 1 << i
                if candidate.bit_count() < q.bit_count():
                    q = candidate
                if k != 0 or q.bit_count() <= 5:
                    break
            if k == 0:
                assert q.bit_count() <= 5
            assert root.score(q)[0] == q.bit_count() - 1
            root.reset(win[k])
            assert root.score(q)[0] == q.bit_count()
            print(json.dumps([clause, [allw[i] for i in bits(q)]], separators=(",", ":")), file=out)
            n[q.bit_count()] += 1
    print("loss witnesses", k, len(f), sorted(n.items()))
    return f


def profile(k, keep):
    root.reset({e: win[k][e] if e in keep else 0 for e in short})
    return root.score(ALL)[0]


def uniform(k):
    root.reset(win[k])
    v, f = root.score(ALL, True)
    z = solve(f)
    print(
        "uniform",
        k,
        "all",
        v,
        "old nine",
        profile(k, prev),
        "clauses",
        len(f),
        "min",
        z[:2],
        list(bits(z[2])),
    )
    return f


def original():
    root.reset(win[3])
    ok = []
    for m in range(1024):
        if m & 4:
            continue
        q = sum(1 << i for i, (_, s, t) in enumerate(allw) if m >> s & 1)
        if root.can(q):
            ok.append(m)
    f = []
    for m in maximal(ok):
        q = sum(1 << i for i, (_, s, t) in enumerate(allw) if m >> s & 1)
        v, c = root.score(q, True)
        assert v == q.bit_count()
        f.extend(c)
    assert all(set(bits(q)) & prev for q in f)
    print("original", sorted(maximal(ok)), solve(minimal(f))[:2])
    return minimal(f)


if __name__ == "__main__":
    F = [check(k) for k in range(4)]
    for ks in [(0, 1), (0, 2), (0, 3), (0, 1, 2)]:
        f = flatten(*(F[k] for k in ks))
        print("together", ks, len(f), solve(f)[:2])
    f = original()
    H = [uniform(k) for k in range(4)]
    for ks in [(0,), (0, 3), (0, 1, 2, 3)]:
        a = flatten(f, *(H[k] for k in ks))
        z = solve(a)
        print("original + uniform", ks, z[:2], list(bits(z[2])))
