"""Frozen evaluation. Usage: python3 evaluate.py DIR   with plain-*.csv, even-*.csv and more-*.csv"""
import glob, sys
import numpy as np
rng = np.random.default_rng(0)
seeds = [l.strip() for l in open(__file__.replace('evaluate.py', 'seeds.txt'))]
arm = {}
for k in ('plain', 'even', 'more'):
    rows = [l.strip().split(',') for f in sorted(glob.glob(f'{sys.argv[1]}/{k}-*.csv')) for l in open(f)]
    arm[k] = {r[0]: [float(x) for x in r[1:]] for r in rows}
    assert len(rows) == len(arm[k]) and set(arm[k]) == set(seeds), k
    x = np.array([arm[k][s] for s in seeds])
    n = x[:, 0]
    ok = n < 999
    print(f'{k:5s}: {len(x)} games, {(~ok).sum()} top outs, mean {n[ok].mean():.2f}, sd {n[ok].std(ddof=1):.2f}, best {n.min():.0f}, <=170 {(n <= 170).sum()}, <=175 {(n <= 175).sum()}, '
          f'player cpu {x[:, 6].sum() / n[ok].sum():.3f} s per lock')
s = [s for s in seeds if all(arm[k][s][0] < 999 for k in arm)]
x = {k: np.array([arm[k][i] for i in s]) for k in arm}
z = {k: np.c_[v[:, 7::2].sum(1), v[:, 8::2].sum(1)] for k, v in x.items()}
half, fair = np.arange(len(s)) % 2, {k: np.empty(len(s)) for k in arm}
for h in (0, 1):  # luck coefficients come from the other half of the seeds, one mean per player
    t = half != h
    X = np.vstack([z[k][t] - z[k][t].mean(0) for k in arm])
    y = np.hstack([x[k][t, 0] - x[k][t, 0].mean() for k in arm])
    w = np.linalg.lstsq(X, y, rcond=None)[0]
    for k in arm:
        fair[k][~t] = x[k][~t, 0] - z[k][~t] @ w
pick = rng.integers(len(s), size=(10000, len(s)))
def show(name, d):
    b = d[pick].mean(1)
    lo, hi = np.percentile(b, [2.5, 97.5])
    print(f'  {name:14s} {d.mean():+.3f} [{lo:+.3f}, {hi:+.3f}], sd {d.std(ddof=1):.2f}')
    return lo, hi
print(f'{len(s)} complete seeds')
for a, b in (('even', 'plain'), ('more', 'even'), ('more', 'plain')):
    print(f'{a} minus {b}')
    show('pieces', x[a][:, 0] - x[b][:, 0])
    lo, hi = show('luck removed', fair[a] - fair[b])
    print('   ', 'a real gain' if hi < 0 else 'no practical effect' if lo > -.2 and hi >= 0 else 'undecided')
