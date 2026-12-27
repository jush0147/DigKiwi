"""slow_games.py FILE..   Whole 100L games of the slow player against V2 Wide 48 Net on the same starts (`slow_games`): slow minus plain, with the luck of the reveals taken off as in #187."""
import sys, numpy as np
G = {}
for f in sys.argv[1:]:
    for v in (l.strip().split(',') for l in open(f)):
        if len(v) == 26: G.setdefault(int(v[1]), {})[v[0]] = [float(x) for x in v[2:]]
names = [n for n in next(iter(G.values()))]; K = [k for k, g in G.items() if len(g) == len(names)]; r = np.random.default_rng(1); X = {n: np.array([G[k][n] for k in K]) for n in names}; I = r.integers(0, len(K), (20000, len(K)))
print(len(K), 'starts finished by all;', sum(len(g) < len(names) for g in G.values()), 'cut short; topped out', *(f'{n} {(x[:, 0] == 999).sum()}' for n, x in X.items()))
for n, x in X.items(): print(f'{n}: mean {x[:, 0].mean():.2f}, sd {x[:, 0].std(ddof=1):.2f}, best {x[:, 0].min():.0f}, at most 170: {(x[:, 0] <= 170).sum()}, at most 175: {(x[:, 0] <= 175).sum()}, {x[:, 1].sum() / x[:, 0].sum():.2f} s a lock, longest {x[:, 2].max() / 1000:.0f} s, {x[:, 21].sum() / x[:, 0].sum():.1f} plays a lock, a choice on {100 * x[:, 23].sum() / x[:, 0].sum():.0f}%, another lock on {100 * x[:, 22].sum() / x[:, 0].sum():.1f}%')
luck = lambda x: x[:, 4:16].sum(1) / .54; a = X[names[0]]                                              # a row won by luck saves 1 / .54 pieces
for n in names[1:]:
    b = X[n]; ok = (a[:, 0] < 999) & (b[:, 0] < 999); show = lambda t, d: print(f'{t}: {d.mean():+.2f} [{np.percentile(d[I].mean(1), 2.5):+.2f}, {np.percentile(d[I].mean(1), 97.5):+.2f}]')
    for s in (.7, 0, 1): show(f'{"MAIN: " if s == .7 else ""}{n} minus {names[0]}, luck off {s}', b[:, 0] - a[:, 0] + s * (luck(b) - luck(a)))
    show('share of games at most 175, in points', 100. * ((b[:, 0] <= 175) * 1. - (a[:, 0] <= 175)))
    for i, t in enumerate(('100 to 80', '80 to 60', '60 to 40', '40 to 20', '20 to 10')): p = lambda x: x[:, 16 + i] - (x[:, 15 + i] if i else 0); show(f'pieces from {t} rows left', p(b) - p(a))
