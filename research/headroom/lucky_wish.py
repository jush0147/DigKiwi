"""lucky_wish.py [coef] BOARDS DIR     The player that needs no extra time: a rule over what the narrowed search of 96 futures itself says (`wish_probe`, SAID): its own word, the mean of the imagined
futures and their lucky price, all against its own best lock. DIR holds SEED.tsv and SEED.said. As in `lucky_words.py` the rule is learned on four fifths of the seeds and priced on the rest, against
the lock of the shipped player. OWN plays the narrowed search's own best lock. With `coef` the rule is learned on all seeds and printed as the engine wants it."""
import sys, os, glob, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from lucky import read, price, cls, PACE, LOCKS
coef = sys.argv[1] == 'coef'; boards, folder = sys.argv[1 + coef:][:2]; T = float(os.environ.get('TILT', 1.67))
W = {tuple(v[:2]): [np.array(x.split(','), float) / 1000 for x in v[2:]] for v in (l.rstrip('\n').split('\t') for f in glob.glob(folder + '/*.tsv') for l in open(f))}
O = {tuple(v[:2]): [float(x) for x in v[2].split(',')] for v in (l.rstrip('\n').split('\t') for f in glob.glob(folder + '/*.said') for l in open(f))}
R = [(v[0], v[1], r) for v, r in zip((l.split('\t', 2) for l in open(boards)), read([boards]))]; seeds = sorted({r[0] for r in R}); at = np.array([seeds.index(r[0]) for r in R]); D = []; own = []; away = 0
for s, t, (_, said, x) in R:
    w, o = W.get((s, t)), O.get((s, t)); assert (w is None) == (len(said) < 2)
    if w is None: D.append([]); own.append(0); continue
    ok = [len(y[2]) == 48 for y in x]; b = min((j for j in range(len(o)) if ok[j]), key=lambda j: o[j]); away += o[b] > 0; own.append(b)
    D.append([(o[j] - o[b], w[j].mean() - w[b].mean(), price(w[j], T) - price(w[b], T), x[j][2].mean() - x[b][2].mean(), price(x[j][3], T) - price(x[b][3], T), j) for j in range(len(o)) if ok[j] and j != b and o[j] - o[b] <= 1])
row = lambda d: [d[0], 1, d[1], d[2]]; y = lambda z, k: np.array([d[k] for d in z])
def learn(z, k): return np.linalg.lstsq(np.array([row(d) for d in z]), y(z, k), rcond=None)[0]
some = lambda keep, c: [d for i in keep for d in D[i] if cls(d[0]) == c]
if coef:
    for c in range(3): z = some(range(len(R)), c); print(f'class {c}: {len(z)} locks, word, constant, mean, price: [' + ', '.join(f'{v:.4f}' for v in learn(z, 4)) + ']')
    sys.exit()
true = lambda i, j, k: 0. if j == 0 else (R[i][2][2][j][2].mean() - R[i][2][2][0][2].mean() if k == 3 else price(R[i][2][2][j][3], T) - price(R[i][2][2][0][3], T))
pick = {'OWN': np.array(own), 'SOFT': np.array(own)}
for f in range(5):
    P = [learn(some(np.flatnonzero(at % 5 != f), c), 4) for c in range(3)]
    for i in np.flatnonzero(at % 5 == f):
        if D[i]: v = [P[cls(d[0])] @ row(d) for d in D[i]]; j = int(np.argmin(v)); pick['SOFT'][i] = D[i][j][5] if v[j] < 0 else own[i]
r = np.random.default_rng(1); B = np.array([np.bincount(r.integers(0, len(seeds), len(seeds)), minlength=len(seeds)) for _ in range(4000)]); size = np.bincount(at, minlength=len(seeds))
say = lambda g: '%+.2f%% [%+.2f, %+.2f]' % tuple(100 / PACE * v for v in (g.mean(), *np.percentile((B @ np.bincount(at, g, len(seeds))) / (B @ size), [2.5, 97.5])))
z = [d for x in D for d in x]; print(f'T {T}: {len(R)} boards, the best own lock was not measured on {away}; corr with the true lucky price: own word %.2f, mean %.2f, price %.2f' % tuple(np.corrcoef(y(z, k), y(z, 4))[0, 1] for k in range(3)))
G = {n: [np.array([-true(i, j, k) for i, j in enumerate(p)]) for k in (3, 4)] for n, p in pick.items()}
for n, p in pick.items(): print(f'  {n:4} another lock than the shipped player on {np.mean(p > 0):5.1%}: average {say(G[n][0])}, lucky games {say(G[n][1])} = {np.exp(T * LOCKS * G[n][1].mean()):.2f} times')
print(f'  SOFT over OWN in lucky games {say(G["SOFT"][1] - G["OWN"][1])}')
