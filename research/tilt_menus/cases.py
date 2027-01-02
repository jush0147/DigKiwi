"""Cross-check illustrative game positions by enumerating all maximal policies."""
from fractions import Fraction
from pathlib import Path
from menus import solve, compile_game
import gzip, json, sys
sys.path.insert(0, '../robust_reveal')
from tilt import missing, build, FULL


def examine(path):
    z = json.load(open(path))
    raw = json.load(gzip.open(str(path)+'.gz'))['stats']
    a, keys, heads = compile_game(z['items'])
    f, moves, run = build(z['o']['garbage_rows'], z['items'])
    policies = {}
    for m, x in zip(moves, run(FULL)):
        n, supports = missing(f, x, 0)
        policies[m] = list(supports)
        assert n == len(policies[m])
    assert [u[:3] for u in f.worlds] == a.worlds
    score = [max(map(a.mass, policies[m])) for m in keys]

    def threshold(x, y):
        if not x & ~y:
            return None
        return Fraction(a.mass(y & ~x), a.mass(x & ~y))

    def cross(x, rivals):
        ratios = [threshold(x, y) for m in rivals for y in policies[m]]
        return max(ratios) if None not in ratios else None

    def beats(m, rivals):
        finite = [(v, x) for x in policies[m] if (v := cross(x, rivals)) is not None]
        if not finite:
            return None
        v, x = min(finite)
        return [str(v), x]

    def ref(lo, hi):
        # All menu subsets and corners determined by attainable supports.
        def wins(mask):
            return all(any(hi*a.mass(x & ~y) <= lo*a.mass(y & ~x)
                           for j, m in enumerate(keys) if mask >> j & 1 for y in policies[m])
                       for group in policies.values() for x in group)
        good = [m for m in range(1, 1 << len(keys)) if wins(m)]
        ranked = [m for m in good if not any(x > y and not m >> i & 1 and m >> j & 1
                                              for i, x in enumerate(score) for j, y in enumerate(score))]
        res = solve(a, heads, score, lo, hi)
        for k, options in [('opt', good), ('rank', ranked)]:
            assert res[k] in options and res[k].bit_count() == min(map(int.bit_count, options))
        return res

    return dict(worlds=a.worlds, stats=raw, keys=keys, nominal=score, policies=policies,
                pair={m:{r:beats(m, [r]) for r in keys if r != m} for m in keys},
                solo={m:beats(m,[r for r in keys if r != m]) for m in keys},
                tests={str((l,h)):ref(l,h) for l,h in [(1,2),(1,5),(34,591),(1,18),(0,1)]})


if __name__ == '__main__':
    out = Path(sys.argv[1])
    print(json.dumps({j:examine(out/f'ex{j}.json') for j in (5,79,56)}, indent=2))
