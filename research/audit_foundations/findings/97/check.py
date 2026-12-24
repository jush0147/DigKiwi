"""Own recomputation for #97. OMP_NUM_THREADS=1 python3 check.py"""
import csv, glob, gzip, os
import numpy as np
os.chdir(os.path.dirname(os.path.abspath(__file__)))
rng = np.random.default_rng(97)
B = 2000
ci = lambda b: '[%.3f, %.3f]' % tuple(np.percentile(b, [2.5, 97.5]))
print('== 1 crossed games')
def blocks(f): return [list(map(int, l.split(','))) for l in open(f)]
reg = [l.split()[1] for l in open('research/luck/cross.txt') if l.strip()]
X = np.array([r[1:] for s in reg for r in blocks(f'research/luck/results/cross/kite-{s}.csv')], float)
print(X.shape, 'topout games', (X == 999).sum())
def dec(x):
    a, b, c, d = x.T
    tot = ((a - d) ** 2 + (b - c) ** 2).mean() / 4      # independent diagonal games
    pieces = tot - ((a - b) ** 2 + (c - d) ** 2).mean() / 4   # same pieces
    holes = tot - ((a - c) ** 2 + (b - d) ** 2).mean() / 4
    return np.array([holes / tot, pieces / tot, 1 - (holes + pieces) / tot])
for name, x in (('400', X[:400]), ('4000', X)):
    x = x[(x < 999).all(1)]
    b = np.array([dec(x[rng.integers(len(x), size=len(x))]) for _ in range(B)])
    for k, n in enumerate(('holes', 'pieces', 'rest')): print(name, len(x), n, dec(x)[k].round(4), ci(b[:, k]))

print('== 1b same worlds, Kite with other internal dice')
r0, r1 = [], []
for s in reg[:4]:
    f = f'salt/kite-{s}.csv'
    if os.path.exists(f):
        o = blocks(f'research/luck/results/cross/kite-{s}.csv')
        for r in blocks(f):
            if len(r) == 5: r0.append(o[r[0]][1:]); r1.append(r[1:])
if r0:
    u, v = np.array(r0, float), np.array(r1, float)
    ok = (u < 999).all(1) & (v < 999).all(1); u, v = u[ok], v[ok]
    def share(i):
        a, b = u[i].ravel(), v[i].ravel()
        return 1 - ((a - b) ** 2).mean() / (a.var() + b.var())
    n = len(u); b = [share(rng.integers(n, size=n)) for _ in range(B)]
    print(n, 'blocks; same game', (u == v).mean().round(3), 'means', u.mean(), v.mean(), 'share that the world fixes', round(share(np.arange(n)), 3), ci(b))

print('== 2 published 100L games, correlation on the same seed')
known = {}
for f in ('g3', 'g4'):
    for r in csv.DictReader(gzip.open(f'pub/{f}.csv.gz', 'rt')):
        if r['status'] == 'finish': known.setdefault(r['strategy'], {})[r['seed']] = int(r['pieces'])
def corr(p, q):
    k = [s for s in p if s in q]; return len(k), np.corrcoef([p[s] for s in k], [q[s] for s in k])[0, 1]
for a, b in (('wide_v2', 'convert'), ('wide_v2', 'wide_v0'), ('kite', 'wide'), ('kite', 'pivot'), ('kite', 'flux')):
    if a in known and b in known: n, c = corr(known[a], known[b]); print(a, b, n, round(c, 3))

print('== 3 luck removed')
def load(f, c):
    d = {}
    for l in open(f):
        r = l.strip().split(',')
        if r[1 if c == 4 else 1].isdigit(): n = int(r[1])
        else: n = int(r[2])
        if n != 999: z = np.array(r[c:], float); d[r[0]] = np.r_[n, z[0::2].sum(), z[1::2].sum()]
    return d
sets = {'97': {s: load(f'research/luck/results/fair/{s}.csv', 4) for s in ('kite', 'flux', 'wide', 'wide_v2', 'convert')},
        '109': {s: load(f'later/109-{s}.csv', 4) for s in ('plain', 'narrow', 'residual', 'more')},
        '113': {s: load(f'later/113-{s}.csv', 4) for s in ('plain', 'narrow', 'dense')}}
pairs = {'97': [('wide_v2', 'convert'), ('kite', 'flux'), ('wide', 'kite'), ('wide', 'flux')],
         '109': [('narrow', 'plain'), ('residual', 'plain'), ('narrow', 'more'), ('more', 'plain'), ('residual', 'more')],
         '113': [('dense', 'narrow'), ('dense', 'plain'), ('narrow', 'plain')]}
def slope(x):
    y = x - x.mean(0); return np.linalg.lstsq(y[:, 1:], y[:, 0], rcond=None)[0]
for t, d in sets.items():
    if t == '97': print('differs from published', sum(known[s].get(k) != v[0] for s in d for k, v in d[s].items()))
    for s, g in d.items():
        x = np.array(list(g.values())); z = x[:, 1:]
        print(t, s, len(x), 'mean %.2f' % x[:, 0].mean(), 'z', (z.mean(0) / (z.std(0) / len(z) ** .5)).round(2), 'own slope', slope(x).round(2))
    half = {k: i % 2 for i, k in enumerate(sorted({k for g in d.values() for k in g}))}   # by SEED, common to all players
    W = [np.linalg.lstsq(*(lambda c: (c[:, 1:], c[:, 0]))(np.vstack([(lambda x: x - x.mean(0))(np.array([v for k, v in g.items() if half[k] != h])) for g in d.values()])), rcond=None)[0] for h in (0, 1)]
    for a, b in pairs[t]:
        k = [s for s in d[a] if s in d[b]]
        D = np.array([d[a][s] - d[b][s] for s in k]); w = np.array([W[half[s]] for s in k])
        raw, fair = D[:, 0], D[:, 0] - (D[:, 1:] * w).sum(1)
        i = rng.integers(len(k), size=(B, len(k)))
        q = fair[i].var(1) / raw[i].var(1)
        corr2 = np.corrcoef([d[a][s][0] for s in k], [d[b][s][0] for s in k])[0, 1]
        tz = D[:, 1:].mean(0) / (D[:, 1:].std(0) / len(k) ** .5)
        # worst case: slopes wrong by a third either way moves the mean by this much
        print(t, a, '-', b, 'raw %+.3f se %.3f  fair %+.3f se %.3f  left %.3f %s  corr %.2f  z-diff t %s  adj with slopes x0.67/x1.33 %+.3f %+.3f' % (
            raw.mean(), raw.std() / len(k) ** .5, fair.mean(), fair.std() / len(k) ** .5, fair.var() / raw.var(), ci(q), corr2, tz.round(2),
            (raw - .67 * (raw - fair)).mean(), (raw - 1.33 * (raw - fair)).mean()))
print('== 4 authors definition of the split')
x = X[(X < 999).all(1)]; v = x - x.mean(); t = (v ** 2).mean()
h = (v[:, 0] * v[:, 2] + v[:, 1] * v[:, 3]).mean() / 2 / t; p = (v[:, 0] * v[:, 1] + v[:, 2] * v[:, 3]).mean() / 2 / t
print('holes %.4f pieces %.4f rest %.4f' % (h, p, 1 - h - p))
print('== 5 top outs left out: their luck so far, and the shift it causes')
for s in ('kite', 'flux', 'wide', 'wide_v2', 'convert'):
    rows = [l.strip().split(',') for l in open(f'research/luck/results/fair/{s}.csv')]
    z = np.array([[sum(map(float, r[4::2])), sum(map(float, r[5::2]))] for r in rows if r[2] == '999'])
    if len(z): print(s, len(z), z.tolist(), 'shift of the mean, pieces %+.4f' % ((z @ [1.17, .9]).sum() / 1000))
print('== 6 published pairs without the 1,000 scored seeds')
for a, b in pairs['97']:
    k = [s for s in known[a] if s in known[b]]; used = set(sets['97'][a])
    e = np.array([known[a][s] - known[b][s] for s in k if s not in used]); print(a, b, len(e), '%+.2f se %.2f' % (e.mean(), e.std() / len(e) ** .5))
print('== 7 pooled test that revealed luck averages zero, one line per seed set (players averaged)')
for t, d in sets.items():
    groups = [('kite', 'flux', 'wide'), ('wide_v2', 'convert')] if t == '97' else [tuple(d)]
    for g in groups:
        k = [s for s in d[g[0]] if all(s in d[q] for q in g)]
        m = np.mean([[d[q][s][1:] for s in k] for q in g], 0); print(t, g, len(k), 'mean', m.mean(0).round(3), 't', (m.mean(0) / m.std(0) * len(k) ** .5).round(2))
