"""noise.py DEALS FILES..     Why is one trial so noisy? DEALS: the output of `second_deals 48` for boards-all (SALT=1); FILES as for `room.py`.
The gap between a lock and V2 Wide's own in the same future, over the 48 futures of each lock: which share of its variance comes from what the first unseen pieces
and holes are? For one piece or hole at a time by analysis of variance (unbiased, groups of any size), pooled over all locks. What no single one explains is their interplay,
later pieces and holes, and the accidents of the players' own choices. Written after the result of `room.py`; exploratory."""
import sys, numpy as np
deal = {}
for l in open(sys.argv[1]): s, t, x = l.rstrip('\n').split('\t'); deal[s, t] = [y.split(':') for y in x.split(' ')]
def parts(g, lab):
    """Variance between the groups, and within."""
    u, at, n = np.unique(lab, return_inverse=True, return_counts=True); N, a = len(g), len(u)
    if a < 2 or a == N: return 0., g.var(ddof=1)
    m = np.bincount(at, g) / n; msb = (n * (m - g.mean()) ** 2).sum() / (a - 1); msw = ((g - m[at]) ** 2).sum() / (N - a); return (msb - msw) / ((N - (n ** 2).sum() / N) / (a - 1)), msw
for w in 'quick', 'trials':
    tot, by, k, walks = 0., {}, 0, {}
    for f in sys.argv[2:]:
        for l in open(f):
            s, t, c, *x = l.rstrip('\n').split('\t'); r = {}
            for y in x:
                a, v = y.split('='); v0, j = a.split(':')
                if v0 == w: r[int(j)] = np.array(v.split(','), float)
            if len(r) < 2: continue
            d = deal[s, t]; lab = {f'piece {i + 6}': np.array([q[0][i] for q in d]) for i in range(8)}; lab.update({f'hole {i + 1}': np.array([q[1][i] for q in d]) for i in range(5)}); lab['pieces 6 and 7'] = np.array([q[0][:2] for q in d])
            for j in r:
                if not j: continue
                g = r[j] - r[0]; v = g.var(ddof=1); tot += v; k += 1; e = walks.setdefault(s, [0., {}]); e[0] += v
                for n, q in lab.items(): b = parts(g, q)[0]; by[n] = by.get(n, 0.) + b; e[1][n] = e[1].get(n, 0.) + b
    W = np.random.default_rng(1).multinomial(len(walks), np.ones(len(walks)) / len(walks), 4000); T = np.array([e[0] for e in walks.values()])
    def line(n, names): x = np.array([sum(e[1][m] for m in names) for e in walks.values()]); q = np.percentile((W @ x) / (W @ T), [2.5, 97.5]); print(f'  {n:24} {100 * x.sum() / T.sum():5.1f}% [{100 * q[0]:.1f}, {100 * q[1]:.1f}]')
    print(f'{w}: {k} locks, sd of one trial {(tot / k) ** .5:.3f} rows')
    for n in by: line(n, [n])
    line('all pieces, one by one', [n for n in by if n.startswith('piece ')]); line('all holes, one by one', [n for n in by if n.startswith('hole')])
