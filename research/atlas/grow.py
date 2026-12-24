"""How fast does the set of positions that strong play visits grow?
Usage: grow.py LOG..   logs of exit_value log, each a new and independent stretch of play.
A position and its mirror image count as one, except in the first line of each stretch."""
import sys, numpy as np
R = np.dtype([('cap', '<u8'), ('d', '<f4'), ('hand', 'u1'), ('bag', 'u1'), ('holes', '<u2')])
U = np.uint64
ROW = np.array([int(f'{i:010b}'[::-1], 2) for i in range(1024)], 'u8')
SWAP = np.array([0, 1, 2, 4, 3, 6, 5], 'u8')  # I O T S Z J L


def flip(c):
    return sum((ROW[(c >> U(k) & U(1023)).astype(int)] << U(k)) for k in range(0, 60, 10))


def mix(x, y):
    """Two numbers in one, near enough unique."""
    x = (x ^ y * U(0x9e3779b97f4a7c15)) * U(0xbf58476d1ce4e5b9)
    return x ^ x >> U(31)


def keys(r):
    cap, hand = r['cap'], r['hand'].astype('u8')
    hole = [(r['holes'] >> np.uint16(4 * i) & np.uint16(15)).astype('u8') for i in range(4)]
    other = [np.where(h < 10, U(9) - np.minimum(h, U(9)), h) for h in hole]
    m, swap = flip(cap), SWAP[hand]
    back = m < cap
    pick = lambda a, b: np.where(back, b, a)
    c = pick(cap, m)
    yield 'board', cap
    yield 'board, mirrored alike', c
    yield 'board and Hold', mix(c, pick(hand, swap))
    yield 'board, Hold, next hole', mix(mix(c, pick(hand, swap)), pick(hole[0], other[0]))
    yield 'board, Hold, two holes', mix(mix(c, pick(hand, swap)), pick(hole[0] * U(16) + hole[1], other[0] * U(16) + other[1]))


if __name__ == '__main__':
    state, n = {}, 0
    with np.errstate(over='ignore'):
        for f in sys.argv[1:]:
            r = np.fromfile(f, R)
            n += len(r)
            cap = r['cap'].copy()
            for k in (10, 20, 40):
                cap |= cap >> U(k)
            print(f'{n / 1e6:.1f}M positions of play, {np.mean(cap == r["cap"]):.4f} of the new ones cover no cell', flush=True)
            for name, x in keys(r):
                seen, cnt = state.get(name, (np.empty(0, 'u8'), np.empty(0, 'i8')))
                u, k = np.unique(x, return_counts=True)
                at = np.searchsorted(seen, u)
                old = np.zeros(len(u), bool) if not len(seen) else seen[np.minimum(at, len(seen) - 1)] == u
                fresh = k[~old].sum() / len(x)
                cnt[at[old]] += k[old]
                seen, cnt = np.concatenate([seen, u[~old]]), np.concatenate([cnt, k[~old]])
                o = np.argsort(seen)
                state[name] = seen, cnt = seen[o], cnt[o]
                q = np.cumsum(np.sort(cnt)[::-1]) / n
                print(f'  {name}: {len(seen) / 1e6:.2f}M different, {fresh:.4f} of the new stretch never seen before; half of play on '
                      f'{np.searchsorted(q, .5) + 1}, 90% on {np.searchsorted(q, .9) + 1}, 99% on {np.searchsorted(q, .99) + 1}', flush=True)
