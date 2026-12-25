"""duel.py DUELS.csv.. [--fake S]   What is there to win between the first and the second choice, and can counting things find it?
Lines come from `arena duels`. g = rows that the second choice gains on the first when both are played on through the same futures, measured in
two separate halves, so that nothing is chosen and paid by the same luck. Ten-fold, folds are runs of whole threads' stretches of 50 duels.
Worth: gain per lock added to 0.507 rows per lock (197.2 pieces per 100 rows, first order). --fake S: g is made up, -gap + S x standard (row0) + noise."""
import sys, numpy as np
a = sys.argv[1:]; fake = float(a.pop(a.index('--fake') + 1)) if '--fake' in a else None; a = [x for x in a if x != '--fake']; rng = np.random.default_rng(2)
rows, fold, locks = [], [], 0
for n, f in enumerate(a):
    T = {}
    for l in open(f):
        v = l.strip().split(',')
        if len(v) == 52: T.setdefault(v[0], []).append([float(x) for x in v[1:]])
    for k, r in T.items(): locks += r[-1][0] - 60; fold += [(17 * n + int(k) * 5 + i // 50) % 10 for i in range(len(r))]; rows += [x[1:] for x in r]
R, fold = np.array(rows), np.array(fold); X, h = R[:, :-2], R[:, -2:]; gap = X[:, 0]; n = len(R); share = 3 * n / locks
if fake is not None: s = X[:, 23] / X[:, 23].std(); h = (-gap + fake * s)[:, None] + rng.normal(0, (h[:, 0] - h[:, 1]).std() / 2 ** .5, h.shape)
g = h.mean(1); W = rng.integers(0, n, (2000, n)) if n < 9000 else rng.integers(0, n, (400, n))
def say(name, x):
    m = x[W].mean(1); a = [x.mean(), *np.percentile(m, [2.5, 97.5])]; p = [100 / (.507 + share * y) - 100 / .507 for y in a]
    print(f'{name:50} {a[0]:+.4f} [{a[1]:+.4f}, {a[2]:+.4f}] rows a duel, {p[0]:+.2f} [{p[2]:+.2f}, {p[1]:+.2f}] pieces per 100 rows', flush=True)
print(f'{n} duels in {locks:.0f} locks, {share:.2f} a lock; noise of a half {(h[:, 0] - h[:, 1]).std() / 2 ** .5:.2f} rows')
for lo, hi in ((0, .1), (.1, .2), (.2, .3), (.3, .5), (.5, .7), (.7, 1)):
    w = (gap >= lo) & (gap < hi); c = np.cov(h[w, 0], h[w, 1])[0, 1]
    print(f'   said {gap[w].mean():.2f} worse: {w.sum():5} duels, paid {-g[w].mean():.2f} +- {g[w].std() / w.sum() ** .5:.2f} worse, true spread {max(c, 0) ** .5:.2f}')
def ridge(x, y, l2=100.):
    s = x.std(0) + 1e-9; x = np.c_[x / s, np.full(len(x), 1.)]; L = l2 * np.eye(x.shape[1]); L[-1, -1] = 0; b = np.linalg.solve(x.T @ x + L, x.T @ y); return lambda z: np.c_[z / s, np.full(len(z), 1.)] @ b
C = X[:, 2:]; S = np.c_[gap, X[:, 1]]; cross = np.stack([C[:, i] * C[:, j] for i in range(27) for j in range(i, 27)], 1)
q = np.zeros((n, 2))
for k in range(10):
    for i in (0, 1): q[fold == k, i] = ridge(np.c_[gap, h[:, 1 - i]][fold != k], h[fold != k, i])(np.c_[gap, h[:, 1 - i]][fold == k])
say('won by looking at half of the futures', (h * (q > 0)).mean(1))
from math import erf
won = np.zeros(n)
for lo in np.arange(0, 1, .1):
    w = (gap >= lo) & (gap < lo + .1)
    if w.sum() > 9: m, s = g[w].mean(), max(np.cov(h[w, 0], h[w, 1])[0, 1], 1e-9) ** .5; won[w] = s * np.exp(-(m / s) ** 2 / 2) / (2 * np.pi) ** .5 + m * (1 + erf(m / s / 2 ** .5)) / 2
say('won by knowing the truth (if it is bell-shaped)', won)
for name, x in (('gap and rows dug', S), ('and things to count', np.c_[S, C]), ('and their sizes and products', np.c_[S, C, abs(C), cross] if n > 5000 else None)):
    if x is None: continue
    q = np.zeros(n)
    for k in range(10): q[fold == k] = ridge(x[fold != k], g[fold != k], 100. if x.shape[1] < 99 else 1000.)(x[fold == k])
    r = 1 - ((g - q) ** 2).mean() / g.var(); top = np.cov(h[:, 0], h[:, 1])[0, 1] / g.var()
    print(f'{name}: explains {r:.3f} of the paid differences, {top:.3f} is there; changes {(q > 0).mean():.3f} of the duels'); say('   won by it', g * (q > 0))
