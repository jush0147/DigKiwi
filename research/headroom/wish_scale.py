"""How the free rule gains with more futures: the first N of the 384 stored ones, and the learned rule's gain against the noise in the price."""
import sys, os, glob, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from lucky import read, price, cls, PACE
B, F, T = sys.argv[1], sys.argv[2], float(os.environ.get("TILT", 1.67)); Ns = list(map(int, sys.argv[3:]))
W = {}
for f in glob.glob(F + '/*.tsv'):
    for l in open(f): v = l.rstrip('\n').split('\t'); W[tuple(v[:2])] = [np.array(x.split(','), np.float32) / 1000 for x in v[2:]]
O = {tuple(v[:2]): [float(x) for x in v[2].split(',')] for v in (l.rstrip('\n').split('\t') for f in glob.glob(F + '/*.said') for l in open(f))}
R = [(v[0], v[1], r) for v, r in zip((l.split('\t', 2) for l in open(B)), read([B]))]; keep = [i for i, r in enumerate(R) if len(r[2][1]) < 2 or r[:2] in O]; R = [R[i] for i in keep]; seeds = sorted({r[0] for r in R}); at = np.array([seeds.index(r[0]) for r in R])
r = np.random.default_rng(1); BS = np.array([np.bincount(r.integers(0, len(seeds), len(seeds)), minlength=len(seeds)) for _ in range(4000)]); size = np.bincount(at, minlength=len(seeds))
say = lambda g: '%+.2f%% [%+.2f, %+.2f]' % tuple(100 / PACE * v for v in (g.mean(), *np.percentile((BS @ np.bincount(at, g, len(seeds))) / (BS @ size), [2.5, 97.5])))
print(len(R), 'boards of', len(seeds), 'seeds'); G = {}
for n in Ns:
    D, own = [], []
    for s, t, (_, said, x) in R:
        if len(said) < 2: D.append([]); own.append(0); continue
        w = [y[:n] for y in W[s, t]]; o = O[s, t]; ok = [len(y[2]) == 48 for y in x]; b = min((j for j in range(len(o)) if ok[j]), key=lambda j: o[j]); own.append(b); p = [price(y, T) for y in w]
        D.append([((o[j] - o[b], 1, w[j].mean() - w[b].mean(), p[j] - p[b]), price(x[j][3], T) - price(x[b][3], T), j) for j in range(len(o)) if ok[j] and j != b and o[j] - o[b] <= 1])
    pick = np.array(own); Y = [[d[1] for d in x] for x in D]
    for f in range(5):
        Z = [d for i in np.flatnonzero(at % 5 != f) for d in D[i]]; P = [np.linalg.lstsq(np.array([d[0] for d in Z if cls(d[0][0]) == c]), np.array([d[1] for d in Z if cls(d[0][0]) == c]), rcond=None)[0] for c in range(3)]
        for i in np.flatnonzero(at % 5 == f):
            if D[i]: v = [P[cls(d[0][0])] @ d[0] for d in D[i]]; j = int(np.argmin(v)); pick[i] = D[i][j][2] if v[j] < 0 else own[i]
    true = lambda i, j, k: 0. if j == 0 else (R[i][2][2][j][2].mean() - R[i][2][2][0][2].mean() if k else price(R[i][2][2][j][3], T) - price(R[i][2][2][0][3], T))
    g = [np.array([-true(i, j, k) for i, j in enumerate(pick)]) for k in (0, 1)]; G[n] = g; z = [d for x in D for d in x]
    print(f'  {n:3} futures: corr of the price {np.corrcoef([d[0][3] for d in z], [d[1] for d in z])[0, 1]:.3f}, another lock on {np.mean(pick > 0):4.1%}, lucky games {say(g[0])}, average {say(g[1])}; against {Ns[0]} futures {say(g[0] - G[Ns[0]][0])}', flush=True)
