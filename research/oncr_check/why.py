"""why.py HEADROOM DIR   Described after the main result was read. On the same close pairs of the first set: how well do other judges see the measured gap,
and would any weighing of the lead and the rollouts have saved rows (fitted on four fifths of the walks, graded on the rest)?"""
import sys, io, contextlib, numpy as np
with contextlib.redirect_stdout(io.StringIO()): exec(open(__file__.replace('why.py', 'grade.py')).read())
T = w.words([D + 'followed.tsv'])
def corr(a, b, who):
    at, k, R = w.weigh(who, 2000); r = []
    for q in range(2000): c = R[q][at]; x, y = a - np.average(a, weights=c), b - np.average(b, weights=c); r.append((c * x * y).sum() / np.sqrt((c * x * x).sum() * (c * y * y).sum()))
    return np.corrcoef(a, b)[0, 1], *np.percentile(r, [2.5, 97.5])
Q = []
for (who, (s, x), o), b in zip(A, h.measured(D + 'main.csv')):
    if o and o[2] < 100 and min(o[:2]) >= 0 and b in T: i, j = o[:2]; t = T[b]; Q.append((who, diff(x, i, j), o[3], -o[2] / 1000, *(t[f'fw1@{d}'][i] - t[f'fw1@{d}'][j] for d in (2, 3, 4)), (x[i][:12] - x[j][:12]).mean(), (x[i][12:] - x[j][12:]).mean() if min(len(x[i]), len(x[j])) == 48 else np.nan))
who = np.array([q[0] for q in Q]); V = np.array([q[1:] for q in Q], float); V, who = V[np.isfinite(V).all(1)], who[np.isfinite(V).all(1)]; print(len(V), 'close pairs of the first set. Correlation with the measured gap (48 futures, 8 locks by V2 Wide)')
for name, c in (("ONCR's rollouts, 32 futures, 8 locks", 1), ("the player's own lead", 2), ('V2 Wide playing 2 locks, 36 futures', 3), ('V2 Wide playing 3 locks, 36 futures', 4), ('V2 Wide playing 4 locks, 36 futures', 5)): print(f'  {name:40} %+.3f [%+.3f, %+.3f]   spread {V[:, c].std():.3f}' % corr(V[:, c], V[:, 0], who))
print('  12 of the measuring futures with the other 36: %+.3f' % np.corrcoef(V[:, 6], V[:, 7])[0, 1])
rows = A + C; P = [(n, r) for n, r in enumerate(rows) if r[2] and r[2][2] < 100 and min(r[2][:2]) >= 0]; y = np.array([diff(r[1][1], *r[2][:2]) for _, r in P]); X = np.array([(1, r[2][2] / 1000, r[2][3]) for _, r in P]); at = np.unique([r[0] for _, r in P], return_inverse=True)[1]; print()
for name, cols in (('lead alone', [0, 1]), ('rollouts alone', [0, 2]), ('lead and rollouts', [0, 1, 2])):
    g, n = np.zeros(len(rows)), 0
    for f in range(5):
        u = at % 5 != f; b = np.linalg.lstsq(X[u][:, cols], y[u], rcond=None)[0]
        for m in np.flatnonzero(~u):
            if X[m, cols] @ b > 0: g[P[m][0]] = y[m]; n += 1
    show(f'{name}, weighed, {n} changes', g, rows)
print('all close pairs together, weights for (1, lead, rollouts):', np.linalg.lstsq(X, y, rcond=None)[0].round(3))
