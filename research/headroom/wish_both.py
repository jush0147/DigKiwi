"""wish_both.py BOARDS DIR N..     After the fact: do trials and the search's own imagined futures choose better together? The first N stored trials of every lock, the imagined futures of
`wish_probe`, or both, each a line learned on four fifths of the seeds and priced on the rest."""
import sys, os, glob, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from lucky import read, price, cls, PACE, LOCKS
B, F = sys.argv[1:3]; T = 1.67
W = {tuple(v[:2]): [np.array(x.split(','), float) / 1000 for x in v[2:]] for v in (l.rstrip('\n').split('\t') for f in glob.glob(F + '/*.tsv') for l in open(f))}
R = [(v[0], v[1], r) for v, r in zip((l.split('\t', 2) for l in open(B)), read([B]))]; seeds = sorted({r[0] for r in R}); at = np.array([seeds.index(r[0]) for r in R])
r = np.random.default_rng(1); BS = np.array([np.bincount(r.integers(0, len(seeds), len(seeds)), minlength=len(seeds)) for _ in range(4000)]); size = np.bincount(at, minlength=len(seeds))
say = lambda g: '%+.2f%% [%+.2f, %+.2f]' % tuple(100 / PACE * v for v in (g.mean(), *np.percentile((BS @ np.bincount(at, g, len(seeds))) / (BS @ size), [2.5, 97.5])))
def run(n):
    D = []
    for s, t, (_, said, x) in R:
        w = W.get((s, t)); d = []
        if w is not None:
            for j in range(1, len(said)):
                if len(x[j][2]) == 48 and len(x[0][2]) == 48 and len(x[j][0]) == len(x[0][0]):
                    a = [x[j][0][:n].mean() - x[0][0][:n].mean(), price(x[j][1][:n], T) - price(x[0][1][:n], T)] if n else [0, 0]
                    d.append((said[j], 1, *a, w[j].mean() - w[0].mean(), price(w[j], T) - price(w[0], T), x[j][2].mean() - x[0][2].mean(), price(x[j][3], T) - price(x[0][3], T), j))
        D.append(np.array(d) if d else np.zeros((0, 9)))
    out = {}
    for name, cols in (('trials', [0, 1, 2, 3]), ('imagined', [0, 1, 4, 5]), ('both', [0, 1, 2, 3, 4, 5])):
        if n == 0 and name != 'imagined': continue
        g = np.zeros((2, len(R)))
        for f in range(5):
            Z = np.vstack([D[i] for i in np.flatnonzero(at % 5 != f)]); c = np.array([cls(z) for z in Z[:, 0]])
            P = [np.linalg.lstsq(Z[c == k][:, cols], Z[c == k][:, 7], rcond=None)[0] for k in range(3)]
            for i in np.flatnonzero(at % 5 == f):
                if len(D[i]):
                    v = [P[cls(z[0])] @ z[cols] for z in D[i]]; j = int(np.argmin(v))
                    if v[j] < 0: g[:, i] = -D[i][j, 7], -D[i][j, 6]
        out[name] = g; print(f'  {n:2} trials a lock, {name:9}: lucky games {say(g[0])}, average {say(g[1])}')
    if 'both' in out: print(f'     both over trials: {say(out["both"][0] - out["trials"][0])}')
print(len(R), 'boards;', len(R[0][2][2][0][0]), 'trials stored')
for n in map(int, sys.argv[3:]): run(n)
