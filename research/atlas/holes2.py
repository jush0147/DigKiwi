"""holes2.py   After the fact: which few counts carry it, and how much local patterns can say at most (10 folds over all 1,000 sequences)."""
import sys; sys.path.insert(0, 'research/atlas')
from holes import *
d = np.diff(X, axis=1); a = abs(d); m = Y.mean(1)
def cv(F, ridge):
    order = np.random.default_rng(0).permutation(1000); p = np.empty(1000)
    for k in range(10):
        t = order[k::10]; r = np.setdiff1d(order, t); p[t] = fit(F[r], m[r], ridge)[0](F[t])
    return p
def say(name, F, ridges=(1, 30, 100, 300, 1000)):
    F = np.asarray(F, float); F = F[:, None] if F.ndim == 1 else F
    p = max((cv(F, r) for r in ridges), key=lambda p: gain(p)); print('%-46s %3d counts  %.0f%% of the holes\' share' % (name, F.shape[1], 100 * gain(p) / share)); return p
gain = lambda p: 1 - ((Y - p[:, None]) ** 2).mean() / Y.var(); share = shared(Y) / Y.var(ddof=1)
one, back = (a == 1).sum(1), (X[:, 2:] == X[:, :-2]).sum(1)
both = one + back
say('neighbors', one); say('back after two', back); p = say('neighbors + back after two, one number', both)
say('the registered 20', features(X))
def windows(w):
    code = {}; rows = []
    for x in X:
        c = {}
        for i in range(101 - w):
            y = x[i:i + w]; k = min(tuple(y - y.min()), tuple(y.max() - y)); k = k + (min(y.min(), 9 - y.max()) == 0,)
            j = code.setdefault(k, len(code)); c[j] = c.get(j, 0) + 1
        rows.append(c)
    F = np.zeros((1000, len(code)))
    for i, c in enumerate(rows):
        for j, n in c.items(): F[i, j] = n
    return F[:, F.sum(0) >= 100], code
turn = lambda i, j, s: ((a[:, :-1] == i) & (a[:, 1:] == j) & (np.sign(d[:, :-1]) * np.sign(d[:, 1:]) == s)).sum(1)
T = np.stack([turn(i, j, s) for i in range(1, 10) for j in range(1, 10) for s in (1, -1)], 1); say('three in a row: both distances and the turn', T[:, T.sum(0) > 0], (100, 300, 1000, 3000))
F3, _ = windows(3); say('three in a row: exact shape, at a wall or not', F3, (100, 300, 1000, 3000, 10000))
near = np.stack([sum((abs(X[:, k:] - X[:, :-k]) == i).sum(1) for _ in (0,)) for k in range(1, 6) for i in range(0 if k > 1 else 1, 4)], 1); say('distance 0 to 3 between holes 1 to 5 apart', near)
print('per extra one: %.3f pieces; sd of the number %.1f, mean %.1f' % (np.polyfit(both, m, 1)[0], both.std(), both.mean()))
for lo, hi in ((0, 10), (10, 50), (50, 90), (90, 100)):
    q = np.argsort(both, kind='stable')[lo * 10:hi * 10]; print('sequences %2d%% to %3d%% by that number (%d to %d): mean %.2f, at most 157 in %d of %d games, at most 160 in %.1f%%' % (lo, hi, both[q].min(), both[q].max(), Y[q].mean(), (Y[q] <= 157).sum(), Y[q].size, 100 * (Y[q] <= 160).mean()))
b = np.argwhere(Y <= 157); print('games at most 157 on', len(set(b[:, 0])), 'sequences; both games on', sum((Y <= 157).all(1)))
three = [('stairs 1,1 same way', turn(1, 1, 1)), ('zigzag 1,1 back', turn(1, 1, -1)), ('back from 2', turn(2, 2, -1)), ('back from 3', turn(3, 3, -1)), ('back from 4 or more', sum(turn(i, i, -1) for i in range(4, 10)))]
G = np.stack([one] + [x for _, x in three], 1).astype(float); w = fit(G, m)[1]; r = np.random.default_rng(2); B = np.array([fit(G[i], m[i])[1] for i in (r.integers(0, 1000, 1000) for _ in range(1000))])
for (n, x), c, e in zip([('neighbors', one)] + three, w, B.std(0)): print('  %-22s %+.2f ± %.2f per one, mean count %.1f' % (n, c, 1.96 * e, x.mean()))
