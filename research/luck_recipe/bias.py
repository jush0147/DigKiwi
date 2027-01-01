"""bias.py BOARDS ROOM.. -- NAME=FILE..    With endless futures, how much of the true differences between locks (strong follower) a way to try them out would know, beyond the word of V2 Wide."""
import sys, numpy as np; from load import *
k = sys.argv.index('--'); W = boards(sys.argv[1]); D = {}
def read(l): s, t, *x = l.rstrip('\n').split('\t'); return (s, t), x
for f in sys.argv[2:k]:
    for l in open(f): b, x = read(l); D[b] = {(a.split(':')[0], int(a.split(':')[1])): np.array(v.split(','), float) for a, v in (y.split('=') for y in x[1:])}
ways = {}
for a in sys.argv[k + 1:]:
    n, f = a.split('='); ways[n] = {}
    for l in open(f):
        b, x = read(l); d = {}
        for y in x: q, v = y.split('='); q = q.split(':'); d[q[2], int(q[3])] = np.array(v.split(','), float)
        ways[n][b] = {j: (d['in', j] + d['off', j]) / 2 for h, j in d if h == 'in'}
rows = {n: [] for n in ['quick', *ways]}; at = []
for b in W:
    if b not in D or not all(b in w for w in ways.values()): continue
    w = W[b][0]
    for j in range(1, len(w)):
        if ('trials', j) not in D[b] or not all(j in x[b] for x in ways.values()): continue
        g = lambda a, c: ((a - c).mean(), (a - c).var(ddof=1) / len(a))
        s = g(D[b]['trials', j], D[b]['trials', 0]); at.append(b[0])
        a, c = D[b]['trials', j] - D[b]['trials', 0], D[b]['quick', j] - D[b]['quick', 0]; h = len(a) // 2; q = []  # the same futures: one half of them against the other
        for u, v in ((a[:h], c[h:]), (a[h:], c[:h])): q.append((w[j] - w[0], u.mean(), u.var(ddof=1) / h, v.mean(), v.var(ddof=1) / h))
        rows['quick'].append(q)
        for n in ways: rows[n].append((w[j] - w[0], *s, *g(ways[n][b][j], ways[n][b][0])))
at = np.unique(at, return_inverse=True)[1]; N = at.max() + 1; R = np.random.default_rng(1).multinomial(N, np.ones(N) / N, 1000)
def stat(A, c):
    w, s, sn, x, xn = A.T; B = np.c_[np.ones(len(w)), w]; W_ = c[:, None]; q = np.linalg.solve(B.T @ (W_ * B), B.T @ (W_ * np.c_[s, x])); rs, rx = (np.c_[s, x] - B @ q).T; n = c.sum()
    vs, vx, cv = (c * (rs ** 2 - sn)).sum() / n, (c * (rx ** 2 - xn)).sum() / n, (c * rs * rx).sum() / n; return np.array([vs, vx, cv, cv * cv / vs / vx, cv / vx])
for lo, hi in ((0, .1), (.1, .4), (.4, 1.01), (0, 1.01)):
    print(f'word {lo} to {hi}')
    for n, A in rows.items():
        A = np.array(A)
        if A.ndim == 3: x = [stat(A[(A[:, 0, 0] >= lo) & (A[:, 0, 0] < hi), i], np.ones(((A[:, 0, 0] >= lo) & (A[:, 0, 0] < hi)).sum())) for i in (0, 1)]; x = np.mean(x, 0); print(f'  {n:10} true var {x[0]:.4f}  its own {x[1]:.4f}  shared {x[2]:.4f}  slope {x[2] / x[1]:.2f}  R2 {x[2] ** 2 / x[0] / x[1]:.2f}'); continue
        m = (A[:, 0] >= lo) & (A[:, 0] < hi) & (abs(A[:, 1]) < 20) & (abs(A[:, 3]) < 20); x = stat(A[m], np.ones(m.sum())); r = np.percentile([stat(A[m], z[at[m]].astype(float)) for z in R], [2.5, 97.5], 0)
        print(f'  {n:10} {m.sum():5} locks  true var {x[0]:.4f}  its own {x[1]:.4f}  shared {x[2]:.4f}  slope {x[4]:.2f}  R2 {x[3]:.2f} [{r[0][3]:.2f}, {r[1][3]:.2f}]')
