"""grade.py FILE..     Does the best strategy for the short deadline (Astra 2, #337-#340) earn its rows, or borrow them from the board it leaves? Lines of walk.mjs priced by `tastes .. price`.
Total of a world = rows dug in nine locks minus what the board after them costs. Worlds are resampled."""
import sys, numpy as np
W = {}
for f in sys.argv[1:]:
    for l in open(f):
        v = l.rstrip('\n').split('\t')
        if l.endswith('\n') and len(v) == 9: W.setdefault(int(v[0]), {})[v[1]] = (int(v[4]), int(v[6]), *(np.array([float(x) for x in c.split(',')]) / 1000 if c else np.zeros(0) for c in v[7:]))
n = len(W); lost = [w for w, x in W.items() if len(x) < 2 or any(not len(y[2]) for y in x.values())]; X = [x for w, x in W.items() if w not in lost]; T = 1.67
col = lambda who, f: np.array([f(x[who]) for x in X]); rng = np.random.default_rng(1); R = rng.integers(0, len(X), (10000, len(X)))
def say(name, d, unit=''): print(f'{name}: {d.mean():+.3f} [{np.percentile(d[R].mean(1), 2.5):+.3f}, {np.percentile(d[R].mean(1), 97.5):+.3f}]{unit}')
print(f'{n} worlds, {len(lost)} without a price'); same = np.array([np.array_equal(x['astra'][2], x['wide'][2]) and x['astra'][0] == x['wide'][0] for x in X]); print(f'the two end on the same board in {same.mean():.0%}')
for who in ('astra', 'wide'): print(f'{who}: deadline met {col(who, lambda y: y[1]).mean():.1%}, rows in nine locks {col(who, lambda y: y[0]).mean():.3f}, cost of the board left {col(who, lambda y: y[2].mean()).mean():.3f}')
a, b = (np.array([[x[w][0], x[w][2].mean()] for x in X]) for w in ('astra', 'wide')); d = a - b
say('rows dug, astra minus wide', d[:, 0]); say('cost of the board left, astra minus wide', d[:, 1]); t = d[:, 0] - d[:, 1]; say('TOTAL, astra minus wide', t, ' rows'); say('  in pieces saved', t / .5415)
E = {w: np.array([np.exp(T * (x[w][0] - x[w][3])).mean() for x in X]) for w in ('astra', 'wide')}; g = lambda r: np.log(E['astra'][r].mean(-1) / E['wide'][r].mean(-1)) / T; print(f'the same at the price of a record game: {g(slice(None)):+.3f} [{np.percentile(g(R), 2.5):+.3f}, {np.percentile(g(R), 97.5):+.3f}] rows')
met = np.array([x['astra'][1] > x['wide'][1] for x in X]); print(f'where only astra makes the deadline ({met.sum()}): total {t[met].mean():+.3f}' if met.any() else 'no world where only astra makes the deadline')
