"""Two ways to enumerate label orders and all legal insertion slots."""
from itertools import combinations, product
from math import comb


def orders(d, extra):
    n = d + extra
    labels = set(range(n+1))
    for subset in combinations(range(n+1), d):
        last_skip = max(labels.difference(subset))
        early = [x for x in subset if x < last_skip]
        end = list(range(last_skip+1, n+1))
        if not early:
            yield tuple(end)
            continue
        for bits in product(range(2), repeat=len(early)-1):
            saved = early[0]
            before = []
            for bit, x in zip(bits, early[1:]):
                v = [saved, x]
                before.append(v[bit])
                saved = v[1-bit]
            yield tuple(before+[saved]+end)


def direct(d, extra):
    n = d+extra
    ans = {}
    for bits in product(range(2), repeat=n):
        saved = 0
        out = []
        for x, bit in enumerate(bits, 1):
            v = [saved, x]
            out.append(v[bit])
            saved = v[1-bit]
        for kept in combinations(range(n), d):
            pro = tuple(out[t] for t in kept)
            options = ans.setdefault(pro, set())
            if extra == 1:
                j = next(i for i in range(n) if i not in kept)
                options.add(None if j == d else (out[j], j+1))
    return ans


def slots(pro):
    d = len(pro)
    if any(x > i+1 for i, x in enumerate(pro, 1)):
        return set()
    r = next((i for i, x in enumerate(pro, 1) if x == i+1), d+1)
    candidates = set(range(d+2)).difference(pro)
    ans = {(p, i) for p in candidates for i in range(max(1, p), min(d, r)+1)}
    if r > d:
        ans.add(None)
    return ans


for d in range(1, 11):
    line = []
    for k in range(4):
        actual = direct(d, k)
        predict = list(orders(d, k))
        count = 1 + sum(comb(m+k, k)*2**(m-1) for m in range(1, d+1))
        assert len(predict) == count == len(actual) and set(predict) == actual.keys()
        if k == 1:
            assert count == d*2**d+1
            assert all(slots(pro) == options for pro, options in actual.items())
        line.append(count)
    print(d, *line)
