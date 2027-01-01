"""spread.py BOARDS NAME=FILE..    How far the mean gap between a lock and V2 Wide's own varies when it is taken over 4, 8 or 16 futures in a row: the variance over the blocks of the 96 futures
of each lock, pooled, with half of the luck off; divided by that of the first FILE. 95% by whole walks. Only locks that the player may try out (within one row, at most six)."""
import sys, numpy as np
W = {}
for l in open(sys.argv[1]): p = l.rstrip('\n').split('\t'); W[p[0], p[1]] = [float(x.split(',')[3]) for x in p[2].split(';')]
V = {}
for a in sys.argv[2:]:
    n, f = a.split('=')
    for l in open(f):
        s, t, *x = l.rstrip('\n').split('\t'); r = {(y.split('=')[0].split(':')[2], int(y.split('=')[0].split(':')[3])): np.array(y.split('=')[1].split(','), float) for y in x}
        v = {j: (r['in', j] + r['off', j]) / 2 for w, j in r if w == 'in'}
        for j in v:
            if j and W[s, t][j] - W[s, t][0] <= 1: g = v[j] - v[0]; V.setdefault((s, t, j), {})[n] = [g.var(ddof=1)] + [g.reshape(-1, k).mean(1).var(ddof=1) for k in (4, 8, 16)]
names = [a.split('=')[0] for a in sys.argv[2:]]; keys = [k for k in V if len(V[k]) == len(names)]; walks = sorted({k[0] for k in keys}); at = np.array([walks.index(k[0]) for k in keys]); R = np.random.default_rng(1).multinomial(len(walks), np.ones(len(walks)) / len(walks), 10000)
print(len(keys), 'locks,', len(walks), 'walks'); A = {n: np.array([np.bincount(at, [V[k][n][i] for k in keys], len(walks)) for i in range(4)]) for n in names}
for n in names:
    for i, w in enumerate(('one future', 'mean of 4', 'mean of 8', 'mean of 16')): q = np.percentile((R @ A[n][i]) / (R @ A[names[0]][i]), [2.5, 97.5]); print(f'  {n:8} {w:12} variance {A[n][i].sum() / len(keys):.4f}, against {names[0]} {A[n][i].sum() / A[names[0]][i].sum():.3f} [{q[0]:.3f}, {q[1]:.3f}]')
