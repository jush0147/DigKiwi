"""Minimum opening lists for bounded multipliers, and the best nominal rankings."""
from functools import cache
from envelope import compile_game, bits, Limit
import json, sys

BOXES = {'two': (1, 2), 'five': (1, 5), 'free': (0, 1)}


def cover(rows, good, ranked):
    """Minimum hitting set. Ranked forces all strictly better moves before any cutoff tie."""
    @cache
    def hit(todo):
        if not todo:
            return 0
        x = min(todo, key=int.bit_count)
        return min(((1 << j) | hit(tuple(y for y in todo if not (y >> j & 1)))
                    for j in bits(x)), key=lambda a: (a.bit_count(), a))

    if not ranked:
        return hit(tuple(sorted(rows)))
    # The worst best rank among constraints fixes the lowest allowed score.
    level = min(max(good[j] for j in bits(x)) for x in rows)
    required = sum(1 << j for j, v in enumerate(good) if v > level)
    allowed = sum(1 << j for j, v in enumerate(good) if v == level)
    return required | hit(tuple(sorted({x & allowed for x in rows if not x & required})))


def solve(game, heads, good, low, high):
    n = len(heads)
    all_heads = game.either(heads)
    price, gap, calls = game.responses(low, high)
    rows = {}

    def winners(t):
        scores = [price(x, t)[0] for x in heads]
        return sum(1 << j for j, s in enumerate(scores) if s == max(scores))

    def separate(m):
        other = game.either(heads[j] for j in bits(m))
        deficit, tilt = gap(all_heads, other)
        assert deficit == price(all_heads, tilt)[0] - price(other, tilt)[0] >= 0
        if not deficit:
            return True
        cut = winners(tilt)
        assert cut not in rows and not m & cut
        rows[cut] = tilt
        return False

    rows[winners(game.support[all_heads])] = game.support[all_heads]
    menus = []
    for ranked in [False, True]:
        while True:
            m = cover(rows, good, ranked)
            if separate(m):
                menus.append(m)
                break
    optimal, ranked = menus
    assert ranked.bit_count() >= optimal.bit_count()
    # Pairwise test. A single rival is allowed for each rejected opening.
    # Maximal equivalence classes of the preorder are all necessary here.
    if optimal.bit_count() == 1:
        pair = optimal
    else:
        pair = 0
        for i in sorted(range(n), key=lambda j: -good[j]):
            if any(gap(heads[i], heads[j])[0] <= 0 for j in bits(pair)):
                continue
            for j in list(bits(pair)):
                if gap(heads[j], heads[i])[0] <= 0:
                    pair ^= 1 << j
            pair |= 1 << i
    assert optimal.bit_count() <= pair.bit_count()
    # A feasible deterministic policy, taken at nominal weights, for each rival.
    full = game.support[all_heads]
    cert = [price(x, full)[1] for x in heads]
    fixed_rows = []
    for i, a in enumerate(heads):
        fixed_rows.append((1 << i) | sum(
            1 << j for j, y in enumerate(cert) if j != i
            and price(a, full ^ y)[0] <= low * game.mass(y)))
    fixed = cover(fixed_rows, good, False)
    assert pair.bit_count() <= fixed.bit_count()
    # Ties for this diagnostic only: use the smaller encoded placement first.
    order = sorted(range(n), key=lambda i: -good[i])
    prefix = sum(1 << j for j in order[:optimal.bit_count()])
    d, z = gap(all_heads, game.either(heads[j] for j in bits(prefix)))
    assert d >= 0 and (d > 0 or optimal.bit_count() == ranked.bit_count())
    return dict(opt=optimal, rank=ranked, pair=pair, fixed=fixed, prefix=prefix,
                loss=d, test=z if d else 0, calls=calls[0], cuts=list(rows.items()))


def analyze(items):
    game, keys, heads = compile_game(items)
    p, _, _ = game.responses(1, 1)
    good = [p(h)[0] for h in heads]
    out = dict(keys=keys, scores=good, worlds=len(game.worlds), nodes=len(game.nodes))
    for name, (lo, hi) in BOXES.items():
        if not items:
            out[name] = {}
            continue
        try:
            out[name] = solve(game, heads, good, lo, hi)
        except Limit:
            out[name] = None
    sizes = [out[k]['opt'].bit_count() for k in BOXES if out[k]]
    assert sizes == sorted(sizes)
    return out


if __name__ == '__main__':
    for z in map(json.loads, sys.stdin):
        if not z['items']:
            continue
        a = analyze(z['items'])
        t = z.get('t', z.get('result', {}).get('t'))
        if 'result' in z:
            assert dict(zip(a['keys'], a['scores'])) == {m: v[6] for m, v in z['result']['head']}
        print(json.dumps(dict(source=z.get('source', 'robust_reveal'), i=z['i'], t=t, **a),
                         separators=(',', ':')), flush=True)
