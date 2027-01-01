"""level.py BOARDS NAME=FILE..    Does spreading move the mean gap between a lock and V2 Wide's own (half of the luck off)? Its mean over 96 futures less that of the first FILE, over the locks within one row. 95% by whole walks."""
import sys, numpy as np
W = {}
for l in open(sys.argv[1]): p = l.rstrip('\n').split('\t'); W[p[0], p[1]] = [float(x.split(',')[3]) for x in p[2].split(';')]
V = {}
for a in sys.argv[2:]:
    n, f = a.split('=')
    for l in open(f):
        s, t, *x = l.rstrip('\n').split('\t'); r = {(y.split('=')[0].split(':')[2], int(y.split('=')[0].split(':')[3])): np.array(y.split('=')[1].split(','), float).mean() for y in x}; v = {j: (r['in', j] + r['off', j]) / 2 for w, j in r if w == 'in'}
        for j in v:
            if j and W[s, t][j] - W[s, t][0] <= 1: V.setdefault((s, t, j), {})[n] = v[j] - v[0]
names = [a.split('=')[0] for a in sys.argv[2:]]; keys = [k for k in V if len(V[k]) == len(names)]; walks = sorted({k[0] for k in keys}); at = np.array([walks.index(k[0]) for k in keys]); R = np.random.default_rng(1).multinomial(len(walks), np.ones(len(walks)) / len(walks), 10000)
print(len(keys), 'locks; mean gap', names[0], f'{np.mean([V[k][names[0]] for k in keys]):+.4f} rows')
for n in names[1:]: d = np.array([V[k][n] - V[k][names[0]] for k in keys]); q = np.percentile((R @ np.bincount(at, d, len(walks))) / (R @ np.bincount(at)), [2.5, 97.5]); print(f'  {n}: {d.mean():+.4f} [{q[0]:+.4f}, {q[1]:+.4f}]')
