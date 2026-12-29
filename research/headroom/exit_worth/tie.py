"""tie.py BOARDS MENU TRIALS     Ask the exact short solver of #307 only where V2 Wide itself hesitates: among the locks it puts within a gap of its own, take the one with the best chance of the short goal (then of one more dig).
Same boards and prices as worth.py; looked at afterwards, no rule registered. 95% by whole games."""
import sys, os, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')); from lucky import read, price, PACE
V = {tuple(l.split('\t')[:2]): [tuple(int(y) for y in x.split(',')[:3]) for x in l.split('\t')[2].split(';')] for l in open(sys.argv[3])}
M = {}
for l in open(sys.argv[2]):
    s, t, g, n, u, m = l.rstrip('\n').split('\t'); d = {}
    for x in m.split(';') if m else []: *k, a, b = (int(y) for y in x.split(',')); k = tuple(k); d[k] = max(d.get(k, (0, 0)), (a / int(n), b / int(u)))
    M[s, t] = d
key = [tuple(l.split('\t', 2)[:2]) for l in open(sys.argv[1])]; R = read([sys.argv[1]]); assert len(key) == len(R)
seeds = sorted({k[0] for k in key}); at = {s: i for i, s in enumerate(seeds)}; r = np.random.default_rng(1); W = np.array([np.bincount(r.integers(0, len(seeds), len(seeds)), minlength=len(seeds)) for _ in range(5000)])
n = np.bincount([at[k[0]] for k in key], minlength=len(seeds)); print(len(R), 'boards of', len(seeds), 'games')
def ci(s): f = lambda w: 100 * (w @ s) / (w @ n) / PACE; return '%+.3f%% [%+.3f, %+.3f]' % (f(np.ones(len(seeds))), *np.percentile([f(w) for w in W], [2.5, 97.5]))
for gap in (.05, .1, .2, .5, 9.):
    Z = []; close = open_ = 0
    for k, (_, said, x) in zip(key, R):
        m = M.get(k); ok = [j for j in range(len(said)) if len(x[j][2]) == 48 and said[j] <= gap]
        if len(ok) < 2: continue
        close += 1
        if not m: continue
        v = V[k]; q = [m.get(v[j], (0, 0)) for j in ok]; open_ += max(q) > (0, 0); b = max(range(len(ok)), key=lambda i: (q[i], -said[ok[i]]))
        if q[b] > m.get(v[0], (0, 0)): j = ok[b]; Z.append((at[k[0]], x[0][2].mean() - x[j][2].mean(), price(x[0][3], 1.67) - price(x[j][3], 1.67)))
    if not Z: print(f'gap {gap}: {close} boards, nothing to change'); continue
    Z = np.array(Z); g = Z[:, 0].astype(int); print(f'gap {gap}: {close} boards with a rival, the solver has a word on {open_}, changes {len(Z)}: average {ci(np.bincount(g, Z[:, 1], len(seeds)))} ({Z[:, 1].mean():+.3f} rows each, better on {(Z[:, 1] > 0).sum()}), lucky games {ci(np.bincount(g, Z[:, 2], len(seeds)))} ({Z[:, 2].mean():+.3f} each, better on {(Z[:, 2] > 0).sum()})')
