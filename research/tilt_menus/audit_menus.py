"""Check witnesses and menu sufficiency via #452's separate set-family implementation."""
import sys, json, gzip
from collections import Counter
from functools import reduce
from pathlib import Path
from records import games
from menus import BOXES
sys.path.insert(0, '../robust_reveal')
from tilt import build, FULL, missing
from audit import history, atoms, possible, replay, holes, words


def mass(r, s):
    c = lambda x: 1 + (0 < x < 9)
    return 272*c(r)*c(s)//(18-c(r))


def check(z, a, stats):
    if not a['keys']:
        assert not z['items']
        return
    g = 3+len(z['items'][0]['w'])
    keys, good = a['keys'], a['scores']
    worlds = atoms(z['items'], False)
    assert len(worlds) == a['worlds']
    tree = history(z['items'], g, worlds)('0123456789')
    assert sorted(tree) == keys
    nominal = [mass(r, s) for _, r, s, _ in worlds]

    def score(t, w, pick=False):
        if None in t:
            y = t[None]
            val = sum(w[i] for i in range(y.bit_length()) if y >> i & 1)
            return (val, y) if pick else val
        if pick:
            return max(tuple(map(sum, zip(*(score(c, w, True) for c in branch.values()))))
                       for branch in t.values())
        return max(sum(score(c, w) for c in branch.values()) for branch in t.values())

    def values(w):
        return [score({m: tree[m]}, w) for m in keys]

    assert values(nominal) == good
    checks = set()
    for name, (lo, hi) in BOXES.items():
        res = a[name]
        if res is None:
            stats['unresolved'] += 1
            continue
        stats['boxes'] += 1

        def at(mask):
            assert 0 <= mask < 1 << len(worlds)
            return values([v*(hi if mask >> i & 1 else lo) for i, v in enumerate(nominal)])

        cuts = set()
        for moves, tilt in res['cuts']:
            v = at(tilt)
            assert sum(1 << i for i, x in enumerate(v) if x == max(v)) == moves
            cuts.add(moves)
            stats['cuts'] += 1
        assert not possible(frozenset(cuts), res['opt'].bit_count()-1)
        # No smaller ranked prefix even if allowed to choose an arbitrary subset of cutoff ties.
        budget = res['rank'].bit_count()-1
        if budget:
            boundary = sorted(good, reverse=True)[budget-1]
            must = sum(1 << i for i, v in enumerate(good) if v > boundary)
            can = sum(1 << i for i, v in enumerate(good) if v == boundary)
            assert not possible(frozenset(c & can for c in cuts if not c & must),
                                budget - must.bit_count())
        assert not any(x > y and not res['rank'] >> i & 1 and res['rank'] >> j & 1
                       for i, x in enumerate(good) for j, y in enumerate(good))
        if res['loss']:
            v = at(res['test'])
            assert max(v) - max(x for i, x in enumerate(v) if res['prefix'] >> i & 1) == res['loss']
            stats['lossWitnesses'] += 1
        for label in ['opt', 'rank', 'pair', 'fixed'] + ([] if res['loss'] else ['prefix']):
            assert all(c & res[label] for c in cuts)
            checks.add((lo, hi, res[label]))

    if len(keys) == 1:
        return
    cert = [score({m:tree[m]}, nominal, True)[1] for m in keys]
    left = set()
    for lo, hi, menu in checks:
        # A successful test here needs just one retained support per omitted action.
        rest = set(range(len(keys))) - {j for j in range(len(keys)) if menu >> j & 1}
        for j, y in enumerate(cert):
            if not menu >> j & 1:
                continue
            w = [v*(lo if y >> i & 1 else hi) for i, v in enumerate(nominal)]
            rest = {i for i in rest if score({keys[i]:tree[keys[i]]}, w) > lo*good[j]}
            if not rest:
                break
        if rest:
            left.add((lo,hi,menu))
        else:
            stats['direct'] += 1
    checks = left
    if not checks:
        return
    f, moves, run = build(g, z['items'], 1500000)
    try:
        assert f.worlds == worlds
        families = dict(zip(moves, run(FULL)))
        full = reduce(f.either, families.values())
        for m in set(q[2] for q in checks):
            kept = reduce(f.either, (families[x] for j, x in enumerate(keys) if m >> j & 1))
            if kept == full:
                stats['identicalFamily'] += 1
                continue
            # It suffices to check the missing maximal success sets at their
            # own high-on-set, low-elsewhere corners. Use the widest box.
            boxes = [(lo, hi) for lo, hi, menu in checks if menu == m]
            assert (0, 1) not in boxes
            hi = max(t for _, t in boxes)
            n, masks = missing(f, full, kept)
            assert 0 < n <= 200000, (a['i'], a['t'], m, n)
            for x in masks:
                weights = [v*(hi if x >> i & 1 else 1) for i, v in enumerate(nominal)]
                assert f.score(kept, weights) >= sum(v for i, v in enumerate(weights) if x >> i & 1)
                stats['corner'] += 1
            stats['boundedFamily'] += 1
    finally:
        f.free()


if __name__ == '__main__':
    data = map(json.loads, gzip.open(Path(sys.argv[1])/'scores.jsonl.gz'))
    counters = Counter()
    for i, end, obs, queries in games():
        q, h = {}, {}
        counters['games'] += 1
        counters['locks'] += replay(obs, 100-end['cleared'], q, h)
        assert all(h[j] != h[j-1] for j in range(1, len(h)))
        assert all(len(set(q[k] for k in range(j, min(j+7, len(q))))) == min(7, len(q)-j)
                   for j in range(0, len(q), 7))
        for query in queries:
            z, a = json.loads(next(sys.stdin)), next(data)
            assert z['i'] == a['i'] == i and z['t'] == a['t'] == query['t']
            o = obs[z['t']][0]
            w, last = set(words(o)), holes(o)[a['g']-1]
            assert a['unit'] == len(w)*272*(17-(0 < last < 9))
            for x in z['items']:
                assert x['w'] in w and x['R'] != last and not x['mask'] >> x['R'] & 1
            counters['windows'] += 1
            counters['paths'] += z['paths']
            check(z, a, counters)
    assert next(data, None) is None and not sys.stdin.read().strip()
    print(json.dumps(counters, indent=2))
