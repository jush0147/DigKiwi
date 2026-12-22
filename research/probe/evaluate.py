"""Frozen evaluation. Usage: python3 evaluate.py DIR   with 0-*.csv, 16-*.csv and 64-*.csv"""
import glob, sys
import numpy as np
rng = np.random.default_rng(0)
seeds = [l.strip() for l in open(__file__.replace('evaluate.py', 'seeds.txt'))]
arm = {}
for k in ('0', '16', '64'):
    rows = [l.strip().split(',') for f in sorted(glob.glob(f'{sys.argv[1]}/{k}-*.csv')) for l in open(f)]
    arm[k] = {r[0]: [float(x) for x in r[1:]] for r in rows}
    assert len(rows) == len(arm[k]) and set(arm[k]) <= set(seeds), k
for k, d in arm.items():
    x = np.array([d[s] for s in seeds if s in d])
    n = x[:, 0]
    ok = n < 999
    print(f'{k:>2} futures: {len(x)} games, {(~ok).sum()} top outs, mean {n[ok].mean():.2f}, sd {n[ok].std(ddof=1):.2f}, best {n.min():.0f}, <=170 {(n <= 170).sum()}, <=175 {(n <= 175).sum()}, '
          f'changed {x[:, 3].sum() / max(1, x[:, 2].sum()):.1%} of tried locks, hoped for {x[:, 4].mean():.2f} rows, player cpu {x[:, 6].sum() / n[ok].sum():.2f} s per lock')
def show(name, d):
    b = [d[i].mean() for i in rng.integers(len(d), size=(10000, len(d)))]
    print(f'  {name:32s} {d.mean():+.2f} [{np.percentile(b, 2.5):+.2f}, {np.percentile(b, 97.5):+.2f}], sd {d.std(ddof=1):.2f}')
for k in ('64', '16'):
    s = [s for s in seeds if all(arm[a].get(s, [999])[0] < 999 for a in ('0', k))]
    a, b = np.array([arm['0'][x] for x in s]), np.array([arm[k][x] for x in s])
    print(f'{k} futures minus V2 Wide, {len(s)} pairs')
    show('pieces', b[:, 0] - a[:, 0])
    show('pieces while 20 rows remained', b[:, 1] - a[:, 1])
    # Luck coefficients come from the other half of the pairs, on both arms together.
    adjusted, half = np.empty(len(s)), np.arange(len(s)) % 2
    z = lambda x: np.c_[x[:, 7::2].sum(1), x[:, 8::2].sum(1)]
    for h in (0, 1):
        X = np.r_[z(a[half != h]), z(b[half != h])]
        side = np.r_[np.zeros((half != h).sum()), np.ones((half != h).sum())]
        y = np.r_[a[half != h, 0], b[half != h, 0]]
        w = np.linalg.lstsq(np.c_[np.ones(len(y)), side, X], y, rcond=None)[0][2:]
        t = half == h
        adjusted[t] = b[t, 0] - z(b[t]) @ w - a[t, 0] + z(a[t]) @ w
    show('pieces, luck removed', adjusted)
