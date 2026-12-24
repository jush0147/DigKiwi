"""regions.py BATCH_RESULTS   Are boards that a player who sees more walks into worth more than the net says?"""
import glob, sys
import numpy as np
L = np.array([[float(v) for v in l.split(',')] for f in sorted(glob.glob(sys.argv[1] + '/regions-*/boards.csv')) for l in open(f)], dtype=object)
C = [int(l.split(',')[2]) for f in sorted(glob.glob(sys.argv[1] + '/regions-*/boards.csv')) for l in open(f)]
seed, sight, said, cost = (L[:, i].astype(float) for i in (0, 1, 7, 8)); H = L[:, 3:7].astype(int); dead = cost == 99
print('boards', len(L), 'seeds', len(set(seed)), 'never finished:', {int(s): int(dead[sight == s].sum()) for s in (6, 20)})
err = cost - said; seeds = np.array(sorted(set(seed))); rng = np.random.default_rng(7); ok = ~dead
def by_seed(m, v=err): i = np.searchsorted(seeds, seed[m]); return np.bincount(i, v[m], len(seeds)), np.bincount(i, minlength=len(seeds))
def mean_ci(f, *sums, n=4000):
    I = rng.integers(0, len(seeds), (n, len(seeds))); B = f(*(s[I].sum(1) for s in sums)); return '%+.4f [%+.4f, %+.4f]' % (f(*(s.sum() for s in sums)), *np.percentile(B, (2.5, 97.5)))
for s in (6, 20): m = ok & (sight == s); print('walker sees %2d: boards %d, cost said %.3f, error mean %s sd %.3f' % (s, m.sum(), said[m].mean(), mean_ci(lambda a, b: a / b, *by_seed(m)), err[m].std()))
a, b = by_seed(ok & (sight == 20)), by_seed(ok & (sight == 6)); print('main: sees 20 minus sees 6 ', mean_ci(lambda p, q, u, v: p / q - u / v, *a, *b))
def features(c, h):
    g = np.array([[c >> (10 * y + x) & 1 for x in range(10)] for y in range(6)]); top = np.array([max((y + 1 for y in range(6) if g[y, x]), default=0) for x in range(10)])
    return [g.sum(), top.max(), sum(top) - g.sum(), abs(np.diff(top)).sum(), g[:, h[1]].sum(), g[:, h[2]].sum(), abs(h[1] - h[2]), abs(h[2] - h[3])] + [h[0] == p for p in range(7)]
F = np.array([features(c, h) for c, h in zip(C, H)], float); names = ['cells', 'height', 'covered', 'bumps', 'on next hole', 'on second hole', 'distance 1', 'distance 2']
for i, n in enumerate(names): print('  %-15s sees 6: %.2f  sees 20: %.2f' % (n, F[ok & (sight == 6), i].mean(), F[ok & (sight == 20), i].mean()))
known = {c for c, s in zip(C, sight) if s == 6}; odd = {c for c, s, z in zip(C, sight, seed) if s == 6 and z % 2}
print('of the boards of the walker that sees 20, the other also met %.0f%%; of its own even seeds it met %.0f%% again on odd seeds' % (100 * np.mean([c in known for c, s in zip(C, sight) if s == 20]), 100 * np.mean([c in odd for c, s, z in zip(C, sight, seed) if s == 6 and not z % 2])))
half = seed % 2 == 0; Z = np.hstack([F, F[:, :8] ** 2, said[:, None], np.ones((len(F), 1))]); mu, sd = Z[half & ok].mean(0), Z[half & ok].std(0) + 1e-9; mu[-1], sd[-1] = 0, 1; Z = (Z - mu) / sd
w = np.linalg.solve(Z[half & ok].T @ Z[half & ok] + 30 * np.eye(Z.shape[1]), Z[half & ok].T @ err[half & ok]); p = Z @ w; t = ~half & ok; low = t & (p <= np.quantile(p[t], .1))
print('second: lowest tenth by prediction, held out: %d boards, error against all held out ' % low.sum(), mean_ci(lambda p, q, u, v: p / np.maximum(q, 1) - u / np.maximum(v, 1), *by_seed(low), *by_seed(t)), ' explained of the error %.4f' % (1 - ((err[t] - p[t]) ** 2).sum() / ((err[t] - err[t].mean()) ** 2).sum()))
