"""games.py FILE..   Whole 100L games of `cheap_games` on the same starts: every player minus the first one. Registered: pieces, with 0.7 of the luck of the reveals taken off as in #212."""
import sys, numpy as np
G = {}
for f in sys.argv[1:]:
    for l in open(f):
        v = l.strip().split(',')
        if len(v) == 19: G.setdefault(int(v[1]), {})[v[0]] = np.array([float(x) for x in v[2:14]] + [float(x) for x in v[15:]])
names = list(max(G.values(), key=len)); K = [k for k, g in G.items() if len(g) == len(names)]; X = {n: np.array([G[k][n] for k in K]) for n in names}; R = np.random.default_rng(1).integers(0, len(K), (10000, len(K)))
print(len(K), 'starts finished by all,', len(G) - len(K), 'cut short; topped out', *(f'{n} {(x[:, 0] == 999).sum()}' for n, x in X.items()))
for n, x in X.items(): print(f'{n}: mean {x[:, 0].mean():.3f}, sd {x[:, 0].std(ddof=1):.2f}, best {x[:, 0].min():.0f}, at most 175: {(x[:, 0] <= 175).sum()}, at most 170: {(x[:, 0] <= 170).sum()}; {1000 * x[:, 1].sum() / x[:, 0].sum():.0f} ms a lock, longest {x[:, 2].max():.0f}, {x[:, 9].sum() / x[:, 0].sum():.1f} plays a lock, another lock on {100 * x[:, 10].sum() / x[:, 0].sum():.1f}%')
luck = lambda x: x[:, 12:15].sum(1) / .54; a = X[names[0]]                       # a row won by luck saves 1 / .54 pieces
def show(t, d): m = np.array([d[r].mean() for r in R]); print(f'{t}: {d.mean():+.3f} [{np.percentile(m, 2.5):+.3f}, {np.percentile(m, 97.5):+.3f}], error {d.std(ddof=1) / len(d) ** .5:.3f}')
for n in names[1:]:
    b = X[n]
    for s in (.7, 0., 1.): show(f'{"MAIN " if s == .7 else ""}{n} minus {names[0]}, luck off {s}', b[:, 0] - a[:, 0] + s * (luck(b) - luck(a)))
    show('  share of games at most 175, points', 100. * ((b[:, 0] <= 175) * 1. - (a[:, 0] <= 175)))
    p = lambda x, i, j: (x[:, 0] if j == 5 else x[:, 4 + j]) - (x[:, 4 + i] if i >= 0 else 0)
    for t, i, j in (('100 to 60 rows left', -1, 1), ('60 to 20', 1, 3), ('20 to 10', 3, 4), ('last 10', 4, 5)): show('  pieces from ' + t, p(b, i, j) - p(a, i, j))
    # The same stretches with their own luck taken off where it was read by stretch: above 60, 60 to 20, below.
    for t, i, j, q in (('100 to 60', -1, 1, 12), ('60 to 20', 1, 3, 13), ('last 20', 3, 5, 14)): show('  luck off 0.7, ' + t, p(b, i, j) - p(a, i, j) + .7 / .54 * (b[:, q] - a[:, q]))
