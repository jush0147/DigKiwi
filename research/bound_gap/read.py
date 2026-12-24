"""read.py  What each group of rules costs, from data/lad-WIDTH-LEVEL.csv (locks found) and data/lad-loose.csv (exact)."""
import numpy as np, os
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data'); names = ['real', 'tunnel', 'float', 'any', 'loose']
load = lambda f: {l.split(',')[0]: int(l.split(',')[2]) for l in open(f'{D}/{f}')}
loose = {l.split('-')[0]: int(l.split(',')[1]) for l in open(f'{D}/lad-loose.csv')}
for w in (600, 3000):
    G = [load(f'lad-{w}-{i}.csv') for i in range(4)] + [loose]; K = sorted(set.intersection(*map(set, G)))
    A = np.array([[g[k] for g in G] for k in K], float); B = np.random.default_rng(1).integers(0, len(K), (4000, len(K)))
    q = lambda x: '[%.2f, %.2f]' % tuple(np.percentile(x, [2.5, 97.5])); M = A[B].mean(1)
    print(f'width {w}, {len(K)} games:', *(f'{n} {a:.2f}' for n, a in zip(names, A.mean(0))))
    for i in range(4): print(f'  {names[i]} -> {names[i+1]}: {(A[:, i] - A[:, i+1]).mean():.2f} {q(M[:, i] - M[:, i+1])}')
    s = (M[:, 3] - M[:, 4]) / (M[:, 0] - M[:, 4]); m = A.mean(0); print(f'  share of any -> loose: {(m[3] - m[4]) / (m[0] - m[4]):.1%}', q(100 * s))
