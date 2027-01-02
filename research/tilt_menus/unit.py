"""Exhaustive independent reference for small random information trees."""
import random
from itertools import product
from envelope import Game, bits
from menus import solve, BOXES


def test():
    rng = random.Random(440452)
    tried = 0
    for _ in range(300):
        n = rng.randrange(1, 9)
        m = rng.randrange(2, 7)
        world = [('I', rng.randrange(10), rng.randrange(10)) for i in range(n)]
        game = Game(world)
        universe = (1 << n) - 1

        def draw(pool, depth):
            if depth < 1 or rng.random() < 0.35:
                mask = rng.getrandbits(n) & pool
                return game.leaf(mask), {mask}
            if rng.random() < 0.6:
                a, x = draw(pool, depth-1)
                b, y = draw(pool, depth-1)
                return game.either([a, b]), x | y
            left = rng.getrandbits(n) & pool
            a, x = draw(left, depth-1)
            b, y = draw(pool ^ left, depth-1)
            return game.total([a, b]), {i | j for i, j in product(x, y)}

        h, raw = zip(*(draw(universe, 5) for i in range(m)))
        mass = [game.mass(j) for j in range(1 << n)]
        good = [max(mass[j] for j in x) for x in raw]
        for low, high in BOXES.values():
            result = solve(game, h, good, low, high)
            scores = [tuple(max(low*mass[i] + (high-low)*mass[i & t] for i in x)
                            for x in raw) for t in range(1 << n)]
            winners = {sum(1 << i for i, v in enumerate(s) if v == max(s)) for s in scores}
            ok = [j for j in range(1, 1 << m) if all(j & y for y in winners)]
            ranked = [j for j in ok if all(j >> k & 1 or good[k] <= good[i]
                                          for i in bits(j) for k in range(m))]
            for key, menus in [('opt', ok), ('rank', ranked)]:
                assert result[key] in menus
                assert result[key].bit_count() == min(map(int.bit_count, menus))
            assert result['pair'] in ok and result['fixed'] in ok
            _, check, _ = game.responses(low, high)
            for i in range(m):
                for j in range(m):
                    d, t = check(h[i], h[j])
                    assert (d > 0) == any(s[i] > s[j] for s in scores)
                    if d:
                        assert scores[t][i] - scores[t][j] == d
            tried += 1
    print(tried, 'small tree and box combinations passed')


if __name__ == '__main__':
    test()
