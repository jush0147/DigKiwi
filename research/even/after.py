"""Not registered: spread and tail of 48 against 12 worlds, with and without the 1,000 pairs of research/worlds."""
import glob
import numpy as np
rng = np.random.default_rng(0)
def load(pattern):
    return {r[0]: float(r[1]) for f in glob.glob(pattern) for r in (l.strip().split(',') for l in open(f))}
def pairs(a, b):
    a, b = load(a), load(b)
    s = sorted(set(a) & set(b))
    return np.array([[a[k], b[k]] for k in s])
new = pairs('results/games/plain-*.csv', 'results/games/more-*.csv')
old = pairs('../worlds/results/games/1-*.csv', '../worlds/results/games/4-*.csv')
for name, x in (('4,000 new pairs', new), ('1,000 pairs of worlds', old), ('all 5,000', np.r_[new, old])):
    b = x[rng.integers(len(x), size=(4000, len(x)))]
    ci = lambda f: '{:.2f} [{:.2f}, {:.2f}]'.format(f(x[None])[0], *np.percentile(f(b), [2.5, 97.5]))
    print(name, len(x))
    print('  difference        ', ci(lambda v: (v[..., 1] - v[..., 0]).mean(1)))
    print('  spread ratio      ', ci(lambda v: v[..., 1].std(1) / v[..., 0].std(1)))
    for t in (170, 175, 180):
        print(f'  <= {t}: {(x[:, 0] <= t).sum():5d} -> {(x[:, 1] <= t).sum():5d}, ratio', ci(lambda v: (v[..., 1] <= t).sum(1) / np.maximum((v[..., 0] <= t).sum(1), 1)))
