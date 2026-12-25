"""Replay the 3,000 paired games of #109 as if they had been tested while they were played.
python3 run.py LEAF_DIR [replays] [null draws]     LEAF_DIR holds seeds.txt and results/"""
import glob, itertools, sys
import numpy as np
D = sys.argv[1]; REPLAY = int(sys.argv[2]) if len(sys.argv) > 2 else 400; NULL = int(sys.argv[3]) if len(sys.argv) > 3 else 2000
ALPHA, START = .05, 50
NAMES = tuple(sys.argv[4].split(',')) if len(sys.argv) > 4 else ('plain', 'narrow', 'residual', 'more')
seeds = [l.strip() for l in open(D + '/seeds.txt')]; N = len(seeds)
y, z = {}, {}
for k in NAMES:
    r = {}
    for f in glob.glob(f'{D}/results/{k}-*.csv'):
        for l in open(f): q = l.strip().split(','); r[q[0]] = [float(v) for v in q[1:]]
    v = np.array([r[s] for s in seeds]); assert v.shape == (N, 15) and v[:, 0].max() < 999
    y[k], z[k] = v[:, 0], np.c_[v[:, 3::2].sum(1), v[:, 4::2].sum(1)]
# luck coefficients as in evaluate.py: from the other half, all players
fair, half = {k: np.empty(N) for k in NAMES}, np.arange(N) % 2
for h in (0, 1):
    t = half != h
    w = np.linalg.lstsq(np.vstack([z[k][t] - z[k][t].mean(0) for k in NAMES]), np.hstack([y[k][t] - y[k][t].mean() for k in NAMES]), rcond=None)[0]
    for k in NAMES: fair[k][~t] = y[k][~t] - z[k][~t] @ w
T = np.arange(1, N + 1)
def radius(tstar, alpha=ALPHA):
    r2 = (-2 * np.log(alpha) + np.log(-2 * np.log(alpha)) + 1) / tstar
    return np.sqrt(2 * (T * r2 + 1) / (T**2 * r2) * np.log(np.sqrt(T * r2 + 1) / alpha))
RAD = {t: radius(t) for t in (300, 100, 1000)}
def batch(d):
    "running mean and sd of differences whose luck was removed beforehand"
    m = np.cumsum(d) / T; return m, np.sqrt(np.maximum(np.cumsum(d * d) - T * m * m, 0) / np.maximum(T - 1, 1))
def live(ya, yb, za, zb):
    "the same, with coefficients fitted at every look on the other half of the games so far, two players only"
    c, stats = [], []
    odd = np.arange(N) % 2
    for h in (0, 1):
        on = (odd == h).astype(float); n = np.maximum(np.cumsum(on), 1); xx = np.zeros((N, 2, 2)); xy = np.zeros((N, 2))
        for u, x in ((ya, za), (yb, zb)):
            sx, sy = np.cumsum(x * on[:, None], 0), np.cumsum(u * on)
            xx += np.cumsum(np.einsum('ni,nj->nij', x, x) * on[:, None, None], 0) - np.einsum('ni,nj->nij', sx, sx) / n[:, None, None]
            xy += np.cumsum(x * (u * on)[:, None], 0) - sx * sy[:, None] / n[:, None]
        c.append(np.einsum('nij,nj->ni', np.linalg.inv(xx + 1e-9 * np.eye(2)), xy))
        e = np.c_[ya - yb, za - zb]; stats.append((np.cumsum(e * on[:, None], 0), np.cumsum(np.einsum('ni,nj->nij', e, e) * on[:, None, None], 0)))
    s, q = np.zeros(N), np.zeros(N)
    for h in (0, 1):
        g = np.c_[np.ones(N), -c[1 - h]]; s += np.einsum('ni,ni->n', stats[h][0], g); q += np.einsum('ni,nij,nj->n', g, stats[h][1], g)
    m = s / T; return m, np.sqrt(np.maximum(q - T * m * m, 0) / np.maximum(T - 1, 1))
def stop(m, sd, rad):
    hit = np.abs(m[START - 1:]) > (sd * rad)[START - 1:]; i = hit.argmax(); return (i + START, m[i + START - 1]) if hit.any() else (0, 0.)
naive = np.where(T % 50 == 0, 1.959964 / np.sqrt(T), 1e9)
rng = np.random.default_rng(20261224)
pairs = list(itertools.combinations(NAMES, 2)); worst = 0
print(f'{N} pairs; stop counts over {REPLAY} shuffles; false alarms over {NULL} draws with replacement')
for b, a in pairs:
    d = fair[a] - fair[b]; full = live(y[a], y[b], z[a], z[b])
    print(f'\n{a} minus {b}: gap {d.mean():+.3f}, sd {d.std(ddof=1):.2f} (raw {(y[a] - y[b]).mean():+.3f}, sd {(y[a] - y[b]).std(ddof=1):.2f}; live {full[0][-1]:+.3f}, sd {full[1][-1]:.2f}); '
          f'fixed size for 90% power {((1.96 + 1.2816) * d.std(ddof=1) / d.mean())**2:.0f}', flush=True)
    out = {}
    for _ in range(REPLAY):
        p = rng.permutation(N); r = {'batch': batch(d[p]), 'live': live(y[a][p], y[b][p], z[a][p], z[b][p])}
        for k, v in r.items():
            for t in RAD: out.setdefault((k, t), []).append(stop(*v, RAD[t]))
    for (k, t), v in sorted(out.items(), key=lambda q: (q[0][1] != 300, q[0][1], q[0][0])):
        n, m = np.array(v).T; got = n > 0; e = np.where(got, n, np.inf); med, hi = np.sort(e)[[len(e) // 2, int(.9 * len(e))]]
        extra = f', gap at stop {m[got].mean():+.2f}, wrong way {(m[got] * d.mean() < 0).mean():.1%}' if got.any() else ''
        print(f'  {k:5s} t*={t:<4d} median {med:5.0f}  90% by {hi:5.0f}  never {(~got).mean():5.1%}  within 300 {(e <= 300).mean():5.1%}{extra}')
    f = {}
    for _ in range(NULL):
        p = rng.integers(N, size=N); v = batch(d[p] - d.mean()); w = live(y[a][p] - full[0][-1], y[b][p], z[a][p], z[b][p])
        for k, x in (('batch', v), ('live', w)):
            f[k] = f.get(k, 0) + (stop(*x, RAD[300])[0] > 0); f[k + ' naive'] = f.get(k + ' naive', 0) + (stop(*x, naive)[0] > 0)
    worst = max(worst, f['batch'] / NULL, f['live'] / NULL)
    print('  false alarms: ' + ', '.join(f'{k} {v / NULL:.1%}' for k, v in f.items()), flush=True)
print(f'\nworst false alarm rate {worst:.1%}, limit 6%:', 'pass' if worst <= .06 else 'STOP')
