"""Not registered. The curve 157..161 of rare-depth (24 groups) beside #116, and the shift needed from it. Usage: odds_after.py ODDS DEPTH_PLAIN C"""
import glob, sys, numpy as np
read = lambda d: np.array([[float(v) for v in open(f).read().strip().split(',')[5:]] for f in sorted(glob.glob(d + '/[0-9]*.txt'))])
D, A, C = map(read, sys.argv[1:4]); rng = np.random.default_rng(2); dr = lambda X: X[rng.integers(0, len(X), (10000, len(X)))].mean(1)
print(len(D), len(A), len(C), 'groups'); need = 10.8 / (30 * 86400 * .78)
def curve(d, a, c): return np.log(np.concatenate([[d[20]], a[16:21], c[19:21]]))          # 156 | 157..161 | 162, 163
def x(L, n=need): return np.interp(np.log(n), L, np.arange(8), right=np.nan)
L = curve(D.mean(0), A.mean(0), C.mean(0))
with np.errstate(all='ignore'): S = np.array([curve(*t) for t in zip(dr(D), dr(A), dr(C))])
S = S[np.isfinite(S).all(1)]
print('ln steps 157..163', np.round(np.diff(L), 2)); ci = lambda v: '[%.2f, %.2f]' % tuple(np.nanpercentile(v, [2.5, 97.5]))
print('156 to 161, a piece', round((L[5] - L[0]) / 5, 2), ci((S[:, 5] - S[:, 0]) / 5))
for name, n in (('one hit a month', need), ('a year', need / 12), ('ten years', need / 120)):
    print(name, f'needs {n:.2e} a game, shift {x(L, n):.2f}', ci([x(s, n) for s in S]))
for shift in (2, 3): print(f'shift {shift}: chance times', round(np.exp(np.interp(shift, np.arange(8), L) - L[0]), 1), ci([np.exp(np.interp(shift, np.arange(8), s) - s[0]) for s in S]), 'years a hit %.1f' % (need / np.exp(np.interp(shift, np.arange(8), L)) / 12))
with np.errstate(all='ignore'):
    d, c = dr(D), dr(C); deep = np.log(d[:, 20] / d[:, 17]) / 3; near = np.log(c[:, 20] / c[:, 17]) / 3; m, k = D.mean(0), C.mean(0)
    print('steps over three pieces, 153..156 %.2f' % (np.log(m[20] / m[17]) / 3), ci(deep), '; 160..163 %.2f' % (np.log(k[20] / k[17]) / 3), ci(near), '; difference', ci(deep - near))
