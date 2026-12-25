"""swaps.py SWAPS.csv   Is the correction right where it changes a move? Lines come from `arena swaps`."""
import sys, numpy as np
R = np.array([[float(x) for x in l.split(',')] for l in open(sys.argv[1])]); rng = np.random.default_rng(1)
walked = sum(R[R[:, 0] == k, 1].max() for k in set(R[:, 0])); g = R[:, 4:].mean(1); rate = len(R) / walked
def say(n, w):
    x = g[w]; m = x[rng.integers(0, len(x), (4000, len(x)))].mean(1); a = [x.mean(), *np.percentile(m, [2.5, 97.5])]
    print(f'{n:44} {len(x):4} moves, gains {a[0]:+.3f} [{a[1]:+.3f}, {a[2]:+.3f}] rows; true spread {max(np.cov(R[w, 4], R[w, 5])[0, 1], 0) ** .5:.2f}'); return a
print(f'{len(R)} changed moves in {walked:.0f} locks, one in {1 / rate:.1f}')
a = say('all', np.ones(len(R), bool)); print('   worth by itself ' + ' '.join(f'{100 / (.507 + rate * x) - 100 / .507:+.2f}' for x in a) + ' pieces per 100 rows (first order)')
for n, i, j in (('digs, the correction would not', 1, 0), ('does not dig, the correction would', 0, 1), ('both dig', 1, 1), ('neither digs', 0, 0)): say(n, (R[:, 2] == i) & (R[:, 3] == j))
