"""holes.py   What makes a hole sequence good? Two known games per sequence (results/holes.csv). Fit on the first 700 sequences, checked on the last 300."""
import numpy as np
L = [l.strip().split(',') for l in list(open('research/atlas/results/holes.csv'))[1:]]
H = {}
for p, h, n, s in L: H.setdefault(int(h), [s, []])[1].append(int(n))
ids = sorted(H); X = np.array([[int(c) for c in H[i][0]] for i in ids]); Y = np.array([H[i][1] for i in ids], float)
assert X.shape == (1000, 100) and Y.shape == (1000, 2) and Y.max() < 999
rng = np.random.default_rng(1)
def features(X, k=100):
    X = X[:, :k]; d = abs(np.diff(X, axis=1))
    return np.stack([(d == i).sum(1) for i in range(1, 10)] + [(X == c).sum(1) for c in range(10)] + [(X[:, 2:] == X[:, :-2]).sum(1)], 1).astype(float)
def fit(F, y, ridge=1.):
    m, s = F.mean(0), F.std(0) + 1e-9; Z = (F - m) / s
    w = np.linalg.solve(Z.T @ Z + ridge * np.eye(Z.shape[1]), Z.T @ (y - y.mean())); return lambda G: (G - m) / s @ w + y.mean(), w / s
def shared(Y): return np.cov(Y.T)[0, 1]
def boot(f, *a, n=4000):
    v = [f(*(x[i] for x in a)) for i in (rng.integers(0, len(a[0]), len(a[0])) for _ in range(n))]; return np.percentile(v, (2.5, 97.5)).round(3)
if __name__ == '__main__':
    v = Y.var(ddof=1); print('games %d, mean %.2f, sd %.2f, best %d; at most 157: %d, 160: %d, 165: %d' % (Y.size, Y.mean(), v ** .5, Y.min(), *((Y <= c).sum() for c in (157, 160, 165))))
    share = lambda Y: shared(Y) / Y.var(ddof=1); print('share of the holes: %.3f' % share(Y), boot(share, Y))
    F = features(X); a, b = slice(0, 700), slice(700, 1000)
    say, w = fit(F[a], Y[a].mean(1)); p = say(F[b])
    # Covariance of the prediction with a game over the prediction's own spread: explained variance of one game, without its noise.
    gain = lambda p, Y: 1 - ((Y - p[:, None]) ** 2).mean() / Y.var()
    part = lambda p, Y: gain(p, Y) / share(Y)
    print('held out: explained of a game %.3f' % gain(p, Y[b]), boot(gain, p, Y[b]), ' of the holes\' share (that of all 1,000) %.2f' % (gain(p, Y[b]) / share(Y)), ' correlation with the mean of two games %.3f' % np.corrcoef(p, Y[b].mean(1))[0, 1])
    names = ['distance %d' % i for i in range(1, 10)] + ['column %d' % c for c in range(10)] + ['back after two']
    print('pieces per one more of each, all 1,000:'); f, w = fit(F, Y.mean(1))
    for n, c, x in zip(names, w, F.T): print('  %-15s %+.3f   mean count %.1f   alone %+.3f' % (n, c, x.mean(), np.polyfit(x, Y.mean(1), 1)[0]))
