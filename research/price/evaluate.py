"""Frozen evaluation. Usage: python3 evaluate.py DIR   with wide-*.csv and own-*.csv"""
import glob, sys
import numpy as np
rng = np.random.default_rng(0)
seeds = [l.strip() for l in open(__file__.replace('evaluate.py', 'seeds.txt'))]
want = {'wide': seeds[:64], 'own': seeds[64:]}
data, walk = {}, {}
for w in want:
    data[w], walk[w] = {s: [] for s in want[w]}, {}
    for f in sorted(glob.glob(f'{sys.argv[1]}/{w}-*.csv')):
        for l in open(f):
            r = l.strip().split(',')
            if r[1] == 'end':
                assert r[0] not in walk[w]
                walk[w][r[0]] = [int(x) for x in r[2:]]
            else:
                data[w][r[0]].append([float(x) for x in r[3:]])
    assert set(walk[w]) == set(want[w]), w
    t = np.array(list(walk[w].values())).sum(0)
    n = sum(map(len, data[w].values()))
    print(f'{w}: {len(walk[w])} seeds, {t[0]} boards, {n} changed ({n / t[0]:.1%}), {t[2] / t[1]:.4f} rows per lock, {t[3]} resets')
# Sums per seed, so that a resample of seeds weighs every changed lock the same.
total = {w: np.array([np.r_[len(v), np.sum(v, 0) if v else np.zeros(7)] for v in d.values()]) for w, d in data.items()}
draws = {w: rng.integers(64, size=(10000, 64)) for w in want}
def mean(w, k):
    t = total[w]
    b = t[draws[w]].sum(1)
    return np.r_[t[:, k].sum() / t[:, 0].sum(), b[:, k] / b[:, 0]]
def show(name, v):
    lo, hi = np.percentile(v[1:], [2.5, 97.5])
    print(f'  {name:34s} {v[0]:+.4f} [{lo:+.4f}, {hi:+.4f}]')
    return v[0], lo
for w in want:
    print(f'rows per changed lock on boards of {w}')
    show('promised by the choosing futures', mean(w, 1))
    for i, (who, at) in enumerate((a, b) for a in ('narrow', 'V2 Wide') for b in (10, 20, 40)):
        show(f'{who} plays on, {at} locks', mean(w, 2 + i))
A, B, C, D = mean('wide', 2), mean('wide', 4), mean('wide', 7), mean('own', 7)
print('where the offline gain goes')
for name, v in (('A - B value at the end', A - B), ('B - C who plays on', B - C), ('C - D other boards', C - D)):
    x, lo = show(name, v)
    print('   ', 'a cause' if lo > 0 and x >= A[0] / 3 else 'not shown to be a cause')
g = D * 12.7 * 1.85
print(f'D predicts {g[0]:.2f} pieces a game [{np.percentile(g[1:], 2.5):.2f}, {np.percentile(g[1:], 97.5):.2f}], measured 1.04 [0.31, 1.77]')
gap = g[1:] - rng.normal(1.04, (1.77 - 0.31) / 3.92, 10000)
lo, hi = np.percentile(gap, [2.5, 97.5])
print(f'  difference [{lo:.2f}, {hi:.2f}],', 'compatible' if lo <= 0 <= hi else 'NOT compatible, adopt no cause')
