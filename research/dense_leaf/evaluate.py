"""Frozen evaluation. Usage: python3 evaluate.py DIR [SEEDS]   DIR holds plain-*, narrow-* and dense-*.csv

Development: evaluate.py DIR FIRST-LAST ARM..   compares every arm with the first one."""
import glob, sys
import numpy as np
rng = np.random.default_rng(0)
if len(sys.argv) > 2:
    a, b = map(int, sys.argv[2].split('-'))
    seeds, arms = [str(s) for s in range(a, b + 1)], sys.argv[3:]
else:
    seeds, arms = [l.strip() for l in open(__file__.replace('evaluate.py', 'seeds.txt'))], ['narrow', 'plain', 'dense']
arm = {}
for k in arms:
    files = [f for f in sorted(glob.glob(f'{sys.argv[1]}/{k}-*.csv') + glob.glob(f'{sys.argv[1]}/{k}-*/games.csv'))
             if f[len(sys.argv[1]) + len(k) + 2:].split('.')[0].split('/')[0].isdigit()]
    rows = [l.strip().split(',') for f in files for l in open(f)]
    arm[k] = {r[0]: [float(x) for x in r[1:]] for r in rows}
    assert len(rows) == len(arm[k]) and set(arm[k]) == set(seeds), k
    x = np.array([arm[k][s] for s in seeds])
    assert x.shape[1] == 15
    n = x[:, 0]
    ok = n < 999
    print(f'{k:8s}: {len(x)} games, {(~ok).sum()} top outs, mean {n[ok].mean():.2f} ± {n[ok].std() / ok.sum() ** .5:.2f}, sd {n[ok].std(ddof=1):.2f}, best {n.min():.0f}, '
          f'<=165 {(n <= 165).sum()}, <=170 {(n <= 170).sum()}, <=175 {(n <= 175).sum()}, player cpu {x[ok, 1].sum() / n[ok].sum():.3f} s per lock')
s = [s for s in seeds if all(arm[k][s][0] < 999 for k in arm)]
x = {k: np.array([arm[k][i] for i in s]) for k in arm}
z = {k: np.c_[v[:, 3::2].sum(1), v[:, 4::2].sum(1)] for k, v in x.items()}
half, fair = np.arange(len(s)) % 2, {k: np.empty(len(s)) for k in arm}
for h in (0, 1):  # luck coefficients come from the other half of the seeds, one mean per player
    t = half != h
    X = np.vstack([z[k][t] - z[k][t].mean(0) for k in arm])
    y = np.hstack([x[k][t, 0] - x[k][t, 0].mean() for k in arm])
    w = np.linalg.lstsq(X, y, rcond=None)[0]
    for k in arm:
        fair[k][~t] = x[k][~t, 0] - z[k][~t] @ w
pick = rng.integers(len(s), size=(10000, len(s)))
def show(name, d, level):
    lo, hi = np.percentile(d[pick].mean(1), [50 - level / 2, 50 + level / 2])
    print(f'  {name:14s} {d.mean():+.3f} [{lo:+.3f}, {hi:+.3f}] at {level}%, sd {d.std(ddof=1):.2f}')
    return lo, hi
def compare(a, b, level):
    print(f'{a} minus {b}')
    show('pieces', x[a][:, 0] - x[b][:, 0], level)
    return show('luck removed', fair[a] - fair[b], level)
print(f'{len(s)} complete seeds')
if len(sys.argv) > 2:
    for k in arms[1:]:
        compare(k, arms[0], 95)
    sys.exit()
lo, hi = compare('dense', 'narrow', 95)
print('   ', 'a real gain' if hi < 0 else 'a real loss' if lo > 0 else 'no practical effect' if lo > -.2 else 'undecided')
if hi < 0:
    lo, hi = compare('dense', 'plain', 95)
    print('   ', 'a real gain' if hi < 0 else 'undecided')
print('without a verdict')
compare('narrow', 'plain', 95)
