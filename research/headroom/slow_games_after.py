"""slow_games_after.py FILE..   After the fact: the pairs of `slow_games.py` by how lucky the reveals were, how rare counts compare, and what the last ten rows cost."""
import sys, numpy as np
G = {}
for f in sys.argv[1:]:
    for v in (l.strip().split(',') for l in open(f)):
        if len(v) == 26: G.setdefault(int(v[1]), {})[v[0] != 'plain'] = [float(x) for x in v[2:]]
K = [k for k, g in G.items() if len(g) == 2]; a, b = (np.array([G[k][q] for k in K]) for q in (False, True)); r = np.random.default_rng(1); luck = lambda x: x[:, 4:16].sum(1) / .54; d = b[:, 0] - a[:, 0] + .7 * (luck(b) - luck(a)); both = (luck(a) + luck(b)) / 2; q = np.quantile(both, [0, 1 / 3, 2 / 3, 1])
def show(t, x): m = x[r.integers(0, len(x), (20000, len(x)))].mean(1); print(f'{t}: {x.mean():+.2f} [{np.percentile(m, 2.5):+.2f}, {np.percentile(m, 97.5):+.2f}]')
for i, t in enumerate(('unluckiest third', 'middle third', 'luckiest third')): m = (both >= q[i]) & (both <= q[i + 1]); print(f'   average count {a[m, 0].mean():.1f}', end=' '); show(t, d[m])
show('pieces for the last ten rows', (b[:, 0] - b[:, 20]) - (a[:, 0] - a[:, 20])); show('pieces until eighteen or so rows are left (20)', b[:, 19] - a[:, 19])
s = lambda x, n: np.sort(x[:, 0])[:n].mean()
for n in (12, 58, 115, 289): e = [np.sort(b[i, 0])[:n].mean() - np.sort(a[i, 0])[:n].mean() for i in r.integers(0, len(K), (4000, len(K)))]; print(f'best {n} games of each: {s(a, n):.1f} and {s(b, n):.1f}, {s(b, n) - s(a, n):+.2f} [{np.percentile(e, 2.5):+.2f}, {np.percentile(e, 97.5):+.2f}]')
print('correlation of the two on the same start', np.corrcoef(a[:, 0], b[:, 0])[0, 1].round(2), '; games equal', (a[:, 0] == b[:, 0]).mean().round(3), 'slow fewer', (b[:, 0] < a[:, 0]).mean().round(3)); half = len(K) // 2; show('first half', d[:half]); show('second half', d[half:])
