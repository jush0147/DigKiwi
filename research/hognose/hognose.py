"""hognose.py NAME=FILE..   The gap in average play from the output of `versus`, by game. Written before the data."""
import sys, numpy as np
BASE = 100 / 185.22                                   # rows a lock of V2 Wide 48 Net
rng = np.random.default_rng(1)
for x in sys.argv[1:]:
    name, f = x.split('=')
    R = [l.strip().split(',') for l in open(f)]; ok = [r for r in R if r[1]]
    g = np.array([r[0].rsplit('-', 1)[0] for r in ok]); u, at = np.unique(g, return_inverse=True)
    if len(u) < 8:                                    # few long walks: blocks of 50 locks instead of games
        at = np.arange(len(ok)) // 50; u = np.unique(at)
    same = np.array([float(r[1]) for r in ok]); said = np.array([float(r[2]) for r in ok]); cost = np.array([float(r[3]) for r in ok])
    I = rng.integers(0, len(u), (10000, len(u))); N = np.bincount(at)
    mean = lambda v: (v.mean(), (np.bincount(at, v, len(u))[I].sum(1) / N[I].sum(1)))
    say = lambda m, b: f'{m:.4f} [{np.percentile(b, 2.5):.4f}, {np.percentile(b, 97.5):.4f}]'
    print(f'{name}: {len(R)} locks, {len(R) - len(ok)} unreadable, {len(u)} groups; same lock {same.mean():.3f}; never scored by V2 Wide {np.isnan(said).sum()}')
    m, b = mean(cost); print('  rows lost a lock against V2 Wide', say(m, b))
    p = lambda c: 100 / (BASE - c) - 100 / BASE
    print(f'  pieces per 100 rows more than V2 Wide 48 Net: {p(m):+.2f} [{np.percentile(p(b), 2.5):+.2f}, {np.percentile(p(b), 97.5):+.2f}]')
    d = cost[same == 0]; print(f'  where they differ: {len(d)} locks, mean {d.mean():+.3f} rows, spread {d.std():.2f}, V2 Wide said {np.nanmean(said[same == 0]):.2f}')
    if len(ok[0]) > 5:                                # both halves of the futures
        a, c = (np.array([float(r[i]) for r in ok]) for i in (5, 6))
        for cut in (-.3, .3):
            k = (same == 0) & ((a <= cut) if cut < 0 else (a >= cut))
            if k.sum() > 1:
                b = c[k][rng.integers(0, k.sum(), (10000, k.sum()))].mean(1)
                print(f'  the other half of the futures where the first half says {"better" if cut < 0 else "worse"} by .3: {k.sum()} locks, {c[k].mean():+.3f} [{np.percentile(b, 2.5):+.3f}, {np.percentile(b, 97.5):+.3f}], V2 Wide said {np.nanmean(said[k]):.2f}')
