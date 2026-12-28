"""worth.py BOARDS MENU TRIALS     Does the chance of one more dig (#307) tell which lock is cheaper? BOARDS from `lucky_boards`, MENU from menu.mjs, TRIALS is lucky_trial.tsv (the shipped lock is the first of each list). 95% by whole games. See README.md."""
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
rows = {'tied': [], 'short': []}; swap = []; count = dict(choice=0, asked=0, hope=0, exits=0, tied=0, differ=0, unmeasured=0, shipped_tops=0, shipped_best=0)
for k, (_, said, x) in zip(key, R):
    if len(said) < 2: continue
    count['choice'] += 1
    if k not in M: continue
    count['asked'] += 1; m = M[k]
    if not m: continue
    count['hope'] += 1; top = max(a for a, _ in m.values()); most = max(b for a, b in m.values() if a == top); count['exits'] += int(most > 0)
    v = V[k]; assert len(v) == len(said); ok = [j for j in range(len(v)) if len(x[j][2]) == 48]; c = {j: (x[j][2].mean(), price(x[j][3], 1.67)) for j in ok}; a, e = (np.array([m.get(q, (0, 0))[i] for q in v]) for i in (0, 1)); w = at[k[0]]
    tied = [j for j in ok if a[j] == top]; count['tied'] += len(tied) > 1; count['differ'] += int(len(tied) > 1 and np.ptp(e[tied]) > 0)
    for name, J, z in (('tied', tied, e), ('short', ok, a)):
        if len(J) > 1 and np.ptp(z[J]) > 0:
            X = np.array([(z[j], said[j], *c[j]) for j in J]); X -= X.mean(0); rows[name] += [(w, *q) for q in X]
    if 0 in tied:
        best = max(b for q, (a_, b) in m.items() if a_ == top); count['shipped_tops'] += 1; count['shipped_best'] += int(e[0] == best)
        if best > e[0]:
            J = [j for j in tied if e[j] == e[tied].max()]; j = J[0]
            count['unmeasured'] += int(e[j] < best)
            if e[j] > e[0]: swap.append((w, c[0][0] - c[j][0], c[0][1] - c[j][1], e[j] - e[0], said[j]))
n = np.bincount([at[k[0]] for k in key], minlength=len(seeds)); print(len(R), 'boards of', len(seeds), 'games;', count)
def ci(f): b = [f(w) for w in W]; return '%+.3f [%+.3f, %+.3f]' % (f(np.ones(len(seeds))), *np.nanpercentile(b, [2.5, 97.5]))
for name, what in (('tied', '1. locks tied on the short goal, slope on the chance of one more dig'), ('short', '3. all measured locks, slope on the chance of the short goal')):
    A = np.array(rows[name]); g = A[:, 0].astype(int); outer = np.array([[A[g == i][:, 1:3].T @ A[g == i][:, 1:3]] for i in range(len(seeds))])[:, 0]
    print(f'{what}: {len(A)} locks, spread {A[:, 1].std():.3f}; correlation with V2 Wide\'s word {np.corrcoef(A[:, 1], A[:, 2])[0, 1]:+.2f}')
    for q, y in ((3, 'average'), (4, 'lucky games')):
        inner = np.array([A[g == i][:, 1:3].T @ A[g == i][:, q] for i in range(len(seeds))]); one = lambda w, k: np.linalg.solve(np.tensordot(w, outer, 1), w @ inner)[k]; bare = lambda w: (w @ inner[:, 0]) / (w @ outer[:, 0, 0])
        print(f'   {y}: alone {ci(bare)} rows, beside V2 Wide\'s word {ci(lambda w: one(w, 0))} rows')
Z = np.array(swap); g = Z[:, 0].astype(int); print(f'2. the rule changes {len(Z)} locks ({len(Z) / len(R):.1%} of the boards), chance up {Z[:, 3].mean():.3f}, V2 Wide\'s word worse by {Z[:, 4].mean():.3f}')
for q, y in ((1, 'average'), (2, 'lucky games')): s = np.bincount(g, Z[:, q], len(seeds)); print(f'   {y}: saves {ci(lambda w: 100 * (w @ s) / (w @ n) / PACE)} % of the pace, {Z[:, q].mean():+.3f} rows a changed lock; better on {(Z[:, q] > 0).sum()}, worse on {(Z[:, q] < 0).sum()}')
