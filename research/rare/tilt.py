"""Reads the test of TILT.md. Usage: tilt.py RESULTS   (holds tilt-*/SEED-THETA.txt and mean-THETA-*/games.csv, dev-base-*/games.csv)"""
import glob, os, sys, numpy as np
R, T, rng = sys.argv[1], 161, np.random.default_rng(0)
p = {}
for f in glob.glob(f'{R}/tilt-*/*.txt'):
    b = os.path.basename(f)[:-4].split('-')
    if len(b) == 2 and b[0].isdigit():
        x = open(f).read().strip().split(','); assert len(x) == 26 and x[0] == b[0], f
        p.setdefault(int(b[1]), {})[int(b[0])] = [float(v) for v in x[1:]]
for k in sorted(p):
    x = np.array([p[k][s] for s in sorted(p[k])]); q = x[:, 4:]
    print(f'theta {k}: {len(x)} systems, {x[:, 3].mean():.0f} s each, top outs {x[:, 2].mean():.1f}')
    for t in (157, 158, 159, 160, 161):
        v = q[:, t - T + 20]; print(f'   P(N <= {t}) {v.mean():.3g} ± {v.std(ddof=1) / len(v)**.5:.2g}, largest share of one system {v.max() / max(v.sum(), 1e-300):.0%}')
a = {k: np.array([v[-1] for v in p[k].values()]) for k in p}
for k in sorted(a):
    if k:
        r = [a[k][rng.integers(len(a[k]), size=len(a[k]))].mean() / a[0][rng.integers(len(a[0]), size=len(a[0]))].mean() for _ in range(10000)]
        lo, hi = np.percentile(r, [100 * .05 / 6, 100 - 100 * .05 / 6])
        print(f'theta {k} against 0 at {T}: {a[k].mean() / a[0].mean():.2f} times [{lo:.2f}, {hi:.2f}] at 98.3%')
g = {}
for k, n in [(0, 'dev-base')] + [(k, f'mean-{k}') for k in a if k]:
    g[k] = {int(l.split(',')[0]): float(l.split(',')[1]) for f in glob.glob(f'{R}/{n}-*/games.csv') for l in open(f)}
for k in sorted(g):
    if k and g[k]:
        s = sorted(g[0].keys() & g[k].keys()); d = np.array([g[k][i] - g[0][i] for i in s]); assert max(max(g[k].values()), max(g[0].values())) < 999
        print(f'theta {k}: mean {np.mean([g[k][i] for i in s]):.2f} against {np.mean([g[0][i] for i in s]):.2f} over {len(s)} games, {d.mean():+.2f} ± {d.std(ddof=1) / len(d)**.5:.2f}; <=170: {sum(g[k][i] <= 170 for i in s)} against {sum(g[0][i] <= 170 for i in s)}')
