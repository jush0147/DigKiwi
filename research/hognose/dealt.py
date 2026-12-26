"""dealt.py PIECES GAMES..   The recorded deals played again by V2 Wide (offline, legal information only), 16 times each. Written before any result was seen.
PIECES has name,pieces of the recorded game; GAMES has name,salt,pieces,seconds,.. for the new ones."""
import csv, sys, numpy as np
from math import sqrt
T = {4: 2.776, 21: 2.080, 26: 2.056}                                    # two-sided 95% points of Student's t
H = {r[0]: int(r[1]) for r in csv.reader(open(sys.argv[1]))}; V = {}
for f in sys.argv[2:]:
    for r in csv.reader(open(f)): V.setdefault(r[0], {})[r[1]] = int(r[2])
assert set(V) == set(H) and all(len(v) == 16 for v in V.values()), 'games missing'
N = sorted(H); h = np.array([H[n] for n in N], float); g = np.array([[V[n][str(s)] for s in range(1, 17)] for n in N], float); v = g.mean(1); rng = np.random.default_rng(1)
def ci(x):
    m, e = x.mean(), x.std(ddof=1) / sqrt(len(x)); b = x[rng.integers(0, len(x), (20000, len(x)))].mean(1); t = T[len(x) - 1]
    return f'{m:.2f} [{m - t * e:.2f}, {m + t * e:.2f}] by t; [{np.percentile(b, 2.5):.2f}, {np.percentile(b, 97.5):.2f}] by bootstrap'
R = h <= 165; assert R.sum() == 5
print('record games: recorded', h[R].mean().round(2), '; V2 Wide on the same deals', ci(v[R]))
print('ordinary games: recorded', h[~R].mean().round(2), '; V2 Wide', ci(v[~R])); print('all games: recorded', h.mean().round(2), '; V2 Wide', ci(v))
for n, k in (('ordinary', ~R), ('all', R | True)): print(f'{n}: recorded minus V2 Wide on the same deal {ci((h - v)[k])}')
print('share of the good luck that stays with the deal %.2f (about .2 to .42 between two equal players of ours)' % ((v[~R].mean() - v[R].mean()) / (h[~R].mean() - h[R].mean())))
print('correlation of the recorded pieces with one V2 Wide game %.2f, with its mean of 16 %.2f' % (np.mean([np.corrcoef(h, g[:, s])[0, 1] for s in range(16)]), np.corrcoef(h, v)[0, 1]))
print('V2 Wide on one deal: sd over imagined futures %.2f; sd between deals %.2f' % (sqrt(g.var(1, ddof=1).mean()), sqrt(max(0, v.var(ddof=1) - g.var(1, ddof=1).mean() / 16))))
print('V2 Wide games at 165 or fewer', int((g <= 165).sum()), 'of', g.size, '; best', int(g.min()))
print('\ndeal,recorded,V2 Wide mean,best,worst'); [print(f'{n},{int(a)},{b:.1f},{int(x.min())},{int(x.max())}') for n, a, b, x in sorted(zip(N, h, v, g), key=lambda z: z[1])]
