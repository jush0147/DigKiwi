"""games.py GAME0 GAME1 GAME2 GAME3  Whole known games with four rules for the leftover of a dig (0 real, 1 uncover, 2 placebo, 3 unwall).
Fits locks = c + b1 (#distance 1) + b2 (#distance 2) + b3 (#back in the same column after one), same games for every rule."""
import sys, numpy as np
G = [{l.split(',')[0]: l.strip().split(',')[2:] for l in open(f)} for f in sys.argv[1:]]
keys = sorted(set.intersection(*(set(g) for g in G)))
H = np.array([[int(c) for c in G[0][k][1]] for k in keys]); Y = np.array([[int(g[k][0]) for g in G] for k in keys], float)
d = abs(np.diff(H, axis=1)); X = np.column_stack([np.ones(len(H)), (d == 1).sum(1), (d == 2).sum(1), (H[:, 2:] == H[:, :-2]).sum(1)])
print(len(keys), 'games, failed', (Y >= 999).sum(0)); ok = (Y < 999).all(1); X, Y = X[ok], Y[ok]
rng = np.random.default_rng(1); B = np.array([np.linalg.lstsq(X[i], Y[i], rcond=None)[0] for i in rng.integers(0, len(X), (2000, len(X)))])
b = np.linalg.lstsq(X, Y, rcond=None)[0]
q = lambda v: '[%+.3f, %+.3f]' % tuple(np.percentile(v, [2.5, 97.5]))
for m, n in enumerate(['real', 'uncover', 'placebo', 'unwall', 'moved'][:Y.shape[1]]):
    print(f'{n:8} mean {Y[:, m].mean():.2f}', *(f'{t} {b[i, m]:+.3f} {q(B[:, i, m])}' for i, t in ((1, 'd=1'), (2, 'd=2'), (3, 'aba'))))
    if m: print(f'         real minus this: d=1 {b[1, 0] - b[1, m]:+.3f} {q(B[:, 1, 0] - B[:, 1, m])}, share removed {1 - b[1, m] / b[1, 0]:.0%} {tuple(np.round(np.percentile(1 - B[:, 1, m] / B[:, 1, 0], [2.5, 97.5]), 2))}; aba {b[3, 0] - b[3, m]:+.3f} {q(B[:, 3, 0] - B[:, 3, m])}')
