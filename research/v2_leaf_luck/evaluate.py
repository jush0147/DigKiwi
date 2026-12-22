"""Luck-removed paired difference for #105. Usage: python3 evaluate.py"""
import csv, glob, os
import numpy as np
here = os.path.dirname(os.path.abspath(__file__))
rng = np.random.default_rng(0)
seeds = [l.strip() for l in open(f'{here}/../v2_leaf_eval/blind_seeds_256.txt')]
known = {(r['seed'], r['arm']): (r['status'], int(r['pieces'])) for r in csv.DictReader(open(f'{here}/../v2_leaf_eval/blind_256.csv'))}
arm = {}
for name, key in (('stock', 'wide_v2'), ('v2eval_35', 'v2eval_35')):
    d = {r[0]: [float(x) for x in r[2:3] + r[4:]] for f in glob.glob(f'{here}/results/{key}.csv') for r in csv.reader(open(f))}
    assert set(d) == set(seeds)
    wrong = [s for s in seeds if known[s, name] != ('finish', d[s][0])]
    print(f'{name}: {len(d)} games, {len(wrong)} differ from the published record')
    assert not wrong
    arm[name] = np.array([d[s] for s in seeds])
a, b = arm['stock'], arm['v2eval_35']
half = np.arange(len(seeds)) % 2
z = lambda x: np.c_[x[:, 1::2].sum(1), x[:, 2::2].sum(1)]
fair = [np.empty(len(seeds)), np.empty(len(seeds))]
for h in (0, 1):
    o, t = half != h, half == h
    X = np.c_[np.ones(2 * o.sum()), np.repeat([0, 1], o.sum()), np.r_[z(a[o]), z(b[o])]]
    w = np.linalg.lstsq(X, np.r_[a[o, 0], b[o, 0]], rcond=None)[0][2:]
    print('  pieces per row of luck', w.round(2))
    for f, x in zip(fair, (a, b)):
        f[t] = x[t, 0] - z(x[t]) @ w
def show(name, d):
    m = d[rng.integers(len(d), size=(10000, len(d)))].mean(1)
    print(f'{name:22s} {d.mean():+.3f} [{np.percentile(m, 2.5):+.3f}, {np.percentile(m, 97.5):+.3f}], se {d.std(ddof=1) / len(d) ** .5:.3f}')
raw, clean = b[:, 0] - a[:, 0], fair[1] - fair[0]
show('raw', raw)
show('luck removed', clean)
show('luck itself', raw - clean)
print(f'variance left {clean.var() / raw.var():.1%}, pairs for a half width of 0.3: {(1.96 * clean.std(ddof=1) / .3) ** 2:.0f} instead of {(1.96 * raw.std(ddof=1) / .3) ** 2:.0f}')
print('mean luck in rows, pieces and garbage:', *(f'{n} {z(x).mean(0).round(3)}' for n, x in arm.items()))
print('sd raw', *(f'{x[:, 0].std(ddof=1):.2f}' for x in (a, b)), 'luck removed', *(f'{f.std(ddof=1):.2f}' for f in fair))
