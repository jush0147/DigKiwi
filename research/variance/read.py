"""Reads the runs of PLAN.md. Usage: read.py research/variance/results"""
import glob, sys, numpy as np
rng = np.random.default_rng(0); T, R = np.log(float(sys.argv[2]) if len(sys.argv) > 2 else 2.1), .54; W = (T / R, T * T / 2 / R / R)
B, tried = {}, 0
for f in sorted(glob.glob(sys.argv[1] + '/*.csv')):
    for l in open(f):
        x = l.strip().split(',')
        if x[0] == 'B': B.setdefault((x[1], x[2]), []).append([float(v) for v in x[4:]])
        if x[0] == 'E': tried += int(x[2])
X = np.array([B[k] for k in sorted(B)]).reshape(len(B), -1, 2, 6)   # board, block, mark, sum
def half(blocks, k):
    n = 64 * len(blocks); a, b, aa, bb, ab, eq = X[:, blocks, k].sum(1).T / n; c = n / (n - 1)
    return a - b, ((aa - a * a) - (bb - b * b)) * c, ((aa - a * a) + (bb - b * b)) * c / 2, eq
ci = lambda f: '%.3f [%.3f, %.3f]' % (f(np.arange(len(X))), *np.percentile([f(rng.integers(len(X), size=len(X))) for _ in range(10000)], [2.5, 97.5]))
m = X.shape[1] // 2
print(f'{len(X)} boards kept of {tried}, so about {184 * len(X) / tried:.0f} near ties a game')
for k, name in ((0, '10 locks'), (1, '20 locks')):
    (m1, v1, s1, eq), (m2, v2, s2, _) = half(range(m), k), half(range(m, 2 * m), k)
    print(f'{name}: variance {np.mean(s1 + s2) / 2:.3f}, futures that end alike {eq.mean():.0%}')
    print('  halves of the variance difference correlate', ci(lambda i: np.corrcoef(v1[i], v2[i])[0, 1]))
    print('  halves of the mean difference correlate', ci(lambda i: np.corrcoef(m1[i], m2[i])[0, 1]))
    cov = lambda i: np.mean(v1[i] * v2[i]); print('  true sd of the variance difference', ci(lambda i: np.sqrt(max(cov(i), 0))))
    s = np.sign(v1); print('  the wilder lock of half one, on half two: variance', ci(lambda i: np.mean((s * v2)[i])), 'mean', ci(lambda i: np.mean((s * m2)[i])))
    p, q = np.sign(W[0] * m1 + W[1] * v1), np.sign(m1); gain = (p - q) / 2 * (W[0] * m2 + W[1] * v2)
    print(f'  log chance won per near tie by weighing variance too: {ci(lambda i: gain[i].mean())}, changes {np.mean(p != q):.0%}')
    g = 184 * len(X) / tried; print('  summed over a game, if choices never interfere: times', ci(lambda i: np.exp(g * gain[i].mean())))
