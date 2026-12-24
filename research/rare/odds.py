"""The reading of ODDS.md. Usage: odds.py research/rare/odds research/rare/plain/C"""
import glob, os, sys
import numpy as np

def group(path): return [float(x) for x in open(path).read().strip().split(',')[5:]]
D = []                                                            # <=136 .. <=156: the finished groups from the top of the list
for line in open(f'{sys.argv[1]}/seeds.txt'):
    path = f'{sys.argv[1]}/{line.split()[-1]}.txt'
    if not os.path.exists(path): break
    D.append(group(path))
D, C = np.array(D), np.array([group(f) for f in sorted(glob.glob(f'{sys.argv[2]}/*.txt'))])     # C: <=143 .. <=163
print(f'{len(D)} groups at 156, {len(C)} of #116 at 163' + (': fewer than 8, order of magnitude only' if len(D) < 8 else ''))
for X, top, low in ((D, 156, 150), (C, 163, 157)):
    for t in range(low, top + 1):
        x = X[:, t - top + 20]; m = x.mean()
        print(f'  <={t}: {m:.2e} ({x.std(ddof=1) / len(x) ** .5 / m if m else np.nan:.0%}, {np.count_nonzero(x)} groups)')

rng = np.random.default_rng(1); draw = lambda X: X[rng.integers(0, len(X), (10000, len(X)))].mean(1)
d, c = draw(D), draw(C); ci = lambda x: '[%.2f, %.2f]' % tuple(np.nanpercentile(x, [2.5, 97.5]))
with np.errstate(all='ignore'):
    slope = lambda m: np.log(m[..., 20] / m[..., 16]) / 4         # the mean step from top-4 to top, in log chance a piece
    deep, near = slope(D.mean(0)), slope(C.mean(0)); a, b = slope(d), slope(c)
    print(f'log chance a piece: 152 to 156 {deep:.2f} {ci(a)}; 159 to 163 {near:.2f} {ci(b)}; difference {deep - near:.2f} {ci(a - b)}')
    print(f'draws with nothing at <=152: {np.mean(d[:, 16] == 0):.1%}')
    need = 10.8 / (30 * 86400 * .78)                              # one hit a month expected
    now = D[:, 20].mean(); print(f'need {need:.2e} a game; now {now:.2e} {np.nanpercentile(d[:, 20], [2.5, 97.5])}: {need / now:.0f} months a hit {ci(need / d[:, 20])}')
    def x(p156, m):                                               # where the curve 156, 157 .. 163 crosses the need, log-linear between
        ln = np.log(np.concatenate([[p156], m[14:]])); return np.interp(np.log(need), ln, np.arange(8), right=np.nan)
    mid = x(now, C.mean(0)); xs = np.array([x(p, m) for p, m in zip(d[:, 20], c)])
    print(f'shift needed {mid:.2f} {ci(xs)} pieces; the mean must be {184.3 - mid:.1f}')
