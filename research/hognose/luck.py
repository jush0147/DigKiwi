"""luck.py LUCK.csv PIECES.csv WIDE.csv   Pieces of the recorded games, and what they would have been with average reveals. WIDE: games of V2 Wide 48 Net from `game`."""
import sys, numpy as np
P = dict(l.strip().split(',') for l in open(sys.argv[2])); rng = np.random.default_rng(1); R = .54
H = np.array([[int(P[v[0]]), float(v[1]) / R, float(v[2]) / R] for v in (l.strip().split(',') for l in open(sys.argv[1]))])
W = np.array([[float(v[1])] + [sum(map(float, v[4 + k:16:2])) / R for k in (0, 1)] for v in (l.strip().split(',') for l in open(sys.argv[3])) if v[1] != '999'])
ci = lambda x: '%.2f [%.2f, %.2f]' % ((x.mean(),) + tuple(np.percentile(x[rng.integers(0, len(x), (10000, len(x)))].mean(1), [2.5, 97.5])))
for n, X in (('Hognose, all', H), ('Hognose, over 165', H[H[:, 0] > 165]), ('Hognose, 165 or less', H[H[:, 0] <= 165]), ('V2 Wide 48 Net', W), ('its best tenth', W[np.argsort(W[:, 0], kind='stable')[:len(W) // 10]])):
    t = X[:, 0] + X[:, 1] + X[:, 2]
    print(f'{n:22} {len(X):4} games: pieces {X[:, 0].mean():.2f}, won by pieces {X[:, 1].mean():+.2f}, by garbage {X[:, 2].mean():+.2f}, with average reveals {ci(t)}, sd {X[:, 0].std():.2f} and {t.std():.2f}')
for h in H[np.argsort(H[:, 0], kind='stable')][:6]: print('  %d pieces: by pieces %+.1f, by garbage %+.1f, with average reveals %.0f' % (h[0], h[1], h[2], h.sum()))
t = W.sum(1); b = np.cov(W[:, 0], t)[0, 1] / W[:, 0].var(ddof=1); print(f'in V2 Wide games one piece fewer goes with {b:.2f} fewer after the luck is off')
