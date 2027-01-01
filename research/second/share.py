"""share.py BOARDS SIGHT     The registered reading of part three. BOARDS: lines of `boards-all`; SIGHT: `second_sight 0:96 cheap:4` on them. The variance of the gap between a lock
and V2 Wide's own in one future, with the whole luck of the reveals taken off against half of it; 95% by whole walks; then by the word of the lock, by rows left and by garbage in view."""
import sys, json, numpy as np
W, O = {}, {}
for l in open(sys.argv[1]): p = l.rstrip('\n').split('\t'); W[p[0], p[1]] = [float(x.split(',')[3]) for x in p[2].split(';')]; O[p[0], p[1]] = json.loads(p[4])
A = []
for l in open(sys.argv[2]):
    s, t, *x = l.rstrip('\n').split('\t'); r = {}
    for y in x: k, v = y.split('='); n, j = k.rsplit(':', 1); r[n.rsplit(':', 1)[1], int(j)] = np.array(v.split(','), float)
    for h, j in r:
        if h == 'in' and j:
            raw, off = r['in', j] - r['in', 0], r['off', j] - r['off', 0]; a, b = raw - raw.mean(), (off - raw) - (off - raw).mean(); A.append((s, W[s, t][j] - W[s, t][0], O[s, t]['remaining'], O[s, t]['garbage_rows'], a @ a, a @ b, b @ b, len(raw) - 1, off.mean() - raw.mean()))
s, w, left, g, aa, ab, bb, n, d = [np.array(x) for x in zip(*A)]; at = np.unique(s, return_inverse=True)[1]; K = at.max() + 1; R = np.random.default_rng(1).multinomial(K, np.ones(K) / K, 10000)
def line(name, m):
    v = lambda c: np.bincount(at[m], (aa + 2 * c * ab + c * c * bb)[m], K); one, half, raw = v(1), v(.5), v(0); q = np.percentile((R @ one) / (R @ half), [2.5, 97.5]); N = n[m].sum()
    print(f'{name:26} {m.sum():5} locks, sd: left in {(raw.sum() / N) ** .5:.3f}, whole {(one.sum() / N) ** .5:.3f}, half {(half.sum() / N) ** .5:.3f}; whole / half {one.sum() / half.sum():.3f} [{q[0]:.3f}, {q[1]:.3f}]; best share {-ab[m].sum() / bb[m].sum():.2f}; locks where half is noisier {(half.sum() > 0) * np.mean((ab + .75 * bb)[m] < 0):.2f}')
al = np.ones(len(w), bool); line('MAIN, all', al)
for a, b in ((0, .1), (.1, .4), (.4, 1.01), (1.01, 99)): line(f'word {a} to {b}', (w >= a) & (w < b)) if ((w >= a) & (w < b)).any() else 0
for a, b in ((18, 30), (30, 60), (60, 101)): m = (left >= a) & (left < b); line(f'{a} to {b - 1} rows left', m) if m.any() else 0
for k in np.unique(g): line(f'{k} rows of garbage in view', g == k)
z = np.bincount(at, d, K); u = (R @ z) / (R @ np.bincount(at, minlength=K)); print(f'mean of whole less left in (0 if the luck is fair): {d.mean():+.4f} rows [{np.percentile(u, 2.5):+.4f}, {np.percentile(u, 97.5):+.4f}]')
