"""Reads the runs of REAL.md. Usage: real.py research/variance/results"""
import io, contextlib, glob, sys
with contextlib.redirect_stdout(io.StringIO()): exec(open('research/variance/read.py').read())
T = 1.07; W = (T / R, T * T / 2 / R / R)
ks = sorted(B); pick = [tuple(l.split(',')[1:3]) for l in open('research/variance/real/boards.csv')]; at = [ks.index(k) for k in pick]
Y = {}
for r in range(6):
    rows = {tuple(x[:2]): [float(v) for v in x[4:]] for f in glob.glob(f'research/variance/real/{r}-*.csv') for l in open(f) for x in [l.strip().split(',')] if x[0] != 'E'}
    if any(k not in rows for k in pick): break
    Y[r] = [rows[k] for k in pick]
n = 10 * len(Y); print(f'{len(Y)} full rounds, {n} futures on each of {len(pick)} boards' + ('' if len(Y) > 2 else ': not judged'))
Z = np.array(list(Y.values())).sum(0).reshape(len(pick), 2, 6) / n
rng = np.random.default_rng(0); I = rng.integers(len(pick), size=(10000, len(pick)))
def ci(f): return '%+.3f [%+.3f, %+.3f]' % (f(np.arange(len(pick))), *np.percentile([f(i) for i in I], [2.5, 97.5]))
s = np.sign(half(range(m), 1)[1])[at]
for k, name in ((1, '20 locks (judged)'), (0, '10 locks')):
    a, b, aa, bb, ab, eq = Z[:, k].T; c = n / (n - 1); D = s * ((aa - a * a) - (bb - b * b)) * c; M = s * (a - b)
    m2, v2, *_ = half(range(m, 2 * m), k); D0, M0 = s * v2[at], s * m2[at]
    print(f'{name}: variance {np.mean((aa - a * a) + (bb - b * b)) * c / 2:.3f}, futures that end alike {eq.mean():.0%}')
    print('  D, the stock player', ci(lambda i: D[i].mean()), '; width 16, second half', ci(lambda i: D0[i].mean()), '; ratio', ci(lambda i: D[i].mean() / D0[i].mean()))
    print('  M, the stock player', ci(lambda i: M[i].mean()), '; width 16', ci(lambda i: M0[i].mean()))
    print('  log chance of the wilder lock over the other', ci(lambda i: (W[0] * M + W[1] * D)[i].mean()), '; width 16', ci(lambda i: (W[0] * M0 + W[1] * D0)[i].mean()))
    print('  boards agree between the players: variance difference %.2f, mean difference %.2f' % (np.corrcoef(D, D0)[0, 1], np.corrcoef(s * M, s * M0)[0, 1]))
