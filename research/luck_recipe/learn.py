"""learn.py BOARDS STEPS ROOM..     Does the look of the boards on the way tell more of the true differences (strong follower of #417) than the trial alone? Least squares on means of 4, 8, 16 and 96 futures, fitted on four fifths of the walks."""
import sys, numpy as np; from load import *
W = boards(sys.argv[1]); D = {}
for f in sys.argv[3:]:
    for l in open(f): s, t, _, *x = l.rstrip('\n').split('\t'); D[s, t] = {int(a.split(':')[1]): np.array(v.split(','), float) for a, v in (y.split('=') for y in x) if a[0] == 't'}
X = {k: [] for k in (4, 8, 16, 96)}; T, NT, G, at = [], [], [], []
for b, d in steps(sys.argv[2]):
    if b not in D: continue
    w = W[b][0]
    for j in d:
        if j == 0 or j not in D[b] or w[j] - w[0] > 1: continue
        s = D[b][j] - D[b][0]; raw, p, h, z = [d[j][i] - d[0][i] for i in range(4)]
        if abs(s.mean()) > 20 or abs(raw).max() > 20: continue
        L = np.c_[raw + (p.sum(1) + h.sum(1)) / 2, raw, p, h, z]; T.append(s.mean()); NT.append(s.var(ddof=1) / len(s)); G.append(w[j] - w[0]); at.append(b[0])
        for k in X: X[k].append(L[:96 // k * k].reshape(-1, k, L.shape[1]).mean(1))
T, NT, G = map(np.array, (T, NT, G)); at = np.unique(at, return_inverse=True)[1]; fold = at % 5; N = at.max() + 1; R = np.random.default_rng(1).multinomial(N, np.ones(N) / N, 2000); print(len(T), 'locks')
g = np.digitize(G, [.1, .4]); word = lambda m: np.c_[[(g == i) * v for i in range(3) for v in (np.ones(len(G)), G)]].T
def left(k, c):
    """squared error of every lock, averaged over its groups of k futures, by folds"""
    A = np.array(X[k])[:, :, c] if c else np.zeros((len(T), 1, 0)); m = A.shape[1]; F = np.concatenate([np.repeat(word(0)[:, None], m, 1), A, *([A[:, :, :1] * (g == i)[:, None, None] for i in (1, 2)] if c else [])], 2); e = np.empty(len(T))
    for f in range(5):
        q = fold != f; B = F[q].reshape(-1, F.shape[2]); y = np.repeat(T[q], m); h = np.linalg.solve(B.T @ B + 1e-6 * np.eye(B.shape[1]), B.T @ y); e[~q] = ((T[~q][:, None] - F[~q] @ h) ** 2).mean(1)
    return e, h
base = left(4, [])[0]; true = base.mean() - NT.mean(); print(f'the word alone leaves {base.mean():.4f}, noise of the price {NT.mean():.4f}, so {true:.4f} to know')
for k in X:
    half = None
    for name, c in (('trial, half of the luck', [0]), ('and the looks', [0, *range(12, 17)]), ('every step and the looks', list(range(1, 17)))):
        e, h = left(k, c); half = e if half is None else half; d = np.percentile((R @ np.bincount(at, half - e, N)) / (R @ np.bincount(at, minlength=N)) / true, [2.5, 97.5])
        print(f'{k:3} futures  {name:26} knows {(base - e).mean() / true:.3f}' + ('' if e is half else f'  more {(half - e).mean() / true:+.3f} [{d[0]:+.3f}, {d[1]:+.3f}]'))
