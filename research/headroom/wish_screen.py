"""If the good futures could be known beforehand: the free rule from the best K of 384 futures, best by the mean cost over the locks."""
import os, sys, glob, numpy as np
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'wish_scale.py')).read().split("print(len(R)")[0].replace("Ns = list(map(int, sys.argv[3:]))", "Ns = []"))
ess, share = [], {k: [] for k in (48, 96, 192)}; D0 = []
for s, t, (_, said, x) in R:
    if len(said) < 2: D0.append(None); continue
    w = np.array(W[s, t]); q = w.mean(0); g = np.exp(-T * (q - q.min())); ess.append(g.sum() ** 2 / (g * g).sum()); o = np.sort(g)[::-1]
    for k in share: share[k].append(o[:k].sum() / g.sum())
    D0.append((w, np.argsort(q)))
print(f'384 futures count as {np.median(ess):.0f} [{np.percentile(ess,10):.0f}, {np.percentile(ess,90):.0f}] in the price; share of its weight in the best', {k: f'{np.mean(v):.0%}' for k, v in share.items()}, flush=True)
G = {}
def rule(name, use):
    D, own = [], []
    for d0, (s, t, (_, said, x)) in zip(D0, R):
        if d0 is None: D.append([]); own.append(0); continue
        w, order = d0; o = O[s, t]; ok = [len(y[2]) == 48 for y in x]; b = min((j for j in range(len(o)) if ok[j]), key=lambda j: o[j]); own.append(b); mean, sub = use(w, order)
        low = sub.min(); p = -np.log(np.exp(-T * (sub - low)).mean(1)) / T
        D.append([((o[j] - o[b], 1, mean[j] - mean[b], p[j] - p[b]), price(x[j][3], T) - price(x[b][3], T), j) for j in range(len(o)) if ok[j] and j != b and o[j] - o[b] <= 1])
    pick = np.array(own)
    for f in range(5):
        Z = [d for i in np.flatnonzero(at % 5 != f) for d in D[i]]; P = [np.linalg.lstsq(np.array([d[0] for d in Z if cls(d[0][0]) == c]), np.array([d[1] for d in Z if cls(d[0][0]) == c]), rcond=None)[0] for c in range(3)]
        for i in np.flatnonzero(at % 5 == f):
            if D[i]: v = [P[cls(d[0][0])] @ d[0] for d in D[i]]; j = int(np.argmin(v)); pick[i] = D[i][j][2] if v[j] < 0 else own[i]
    g = np.array([-(0. if j == 0 else price(R[i][2][2][j][3], T) - price(R[i][2][2][0][3], T)) for i, j in enumerate(pick)]); G[name] = g; print(f'  {name:42} lucky games {say(g)}; against the first {say(g - G[next(iter(G))])}', flush=True)
rule('all 384', lambda w, o: (w.mean(1), w)); rule('first 96', lambda w, o: (w[:, :96].mean(1), w[:, :96]))
for k in (96, 48): rule(f'best {k} of 384, mean of the first {k}', lambda w, o: (w[:, :k].mean(1), w[:, o[:k]]))
for k in (96, 48): rule(f'best {k} of 384, their own mean', lambda w, o: (w[:, o[:k]].mean(1), w[:, o[:k]]))
