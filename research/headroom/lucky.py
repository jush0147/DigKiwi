"""lucky.py T FILE..     What the choices are worth in the games that go well, from `lucky_boards`. A lock's cost there is -log(mean(exp(-T c)))/T over its futures, c with the
luck left in (rows): the rows by which the growth of the lucky games falls when it is played. By four fifths of the seeds, two rules are learned from V2 Wide's word and the cheap follower's
futures: MEAN aims at the mean cost with the luck taken off, as the slow player does now, PRICE at that cost of lucky games. On the other fifth both are priced by the futures of V2 Wide's own
kind, which no rule sees. Times a record is likelier: exp(T x rows saved a lock x 140 locks). Seeds are resampled whole."""
import sys, numpy as np
PACE = .535; LOCKS = 140
def read(files):
    out = []
    for l in (l for f in files for l in open(f)):
        v = l.rstrip('\n').split('\t'); locks = [x.split(';') for x in v[4:]]
        if v[1:] and all(len(x) == 5 for x in locks): out.append((v[0], [float(x[0]) for x in locks], [[np.array([float(y) for y in x[1 + q].split(',')]) / 1000 if x[1 + q] else np.zeros(0) for q in range(4)] for x in locks]))
    return out
def price(x, T): return -np.log(np.mean(np.exp(-T * (x - x.mean())))) / T + x.mean() if T else x.mean()
cls = lambda s: int(s >= .1) + int(s >= .4)
def study(R, T, seed=1):
    seeds = sorted({r[0] for r in R}); at = np.array([seeds.index(r[0]) for r in R]); F = max(len(R[0][2][0][0]) if R[0][2] else 0, max((len(x[0]) for r in R for x in r[2]), default=0)); G = max((len(x[2]) for r in R for x in r[2]), default=0)
    D = []      # per board with a choice: words, and per lock (seen mean, seen price, true mean, true price), against the first; None: given up
    for _, s, x in R: D.append([(s[j],) + tuple((lambda a, b: a.mean() - b.mean() if t == 0 else price(a, t) - price(b, t))(x[j][q], x[0][q]) for q, t in ((0, 0), (1, T), (2, 0), (3, T))) if len(x[j][0]) == F and len(x[j][2]) == G else None for j in range(1, len(s))] if len(s) > 1 else [])
    pick = {'MEAN': np.zeros(len(R), int), 'PRICE': np.zeros(len(R), int)}
    for f in range(5):
        for name, seen, true in (('MEAN', 1, 3), ('PRICE', 2, 4)):
            P = []
            for c in range(3):
                z = np.array([d for i in np.flatnonzero(at % 5 != f) for d in D[i] if d and cls(d[0]) == c]); X = np.c_[z[:, 0], np.ones(len(z)), z[:, 1], z[:, 2]] if name == 'PRICE' else np.c_[z[:, 0], np.ones(len(z)), z[:, 1]]; P.append(np.linalg.lstsq(X, z[:, true], rcond=None)[0])
            for i in np.flatnonzero(at % 5 == f): v = [0.] + [P[cls(d[0])] @ ([d[0], 1, d[1], d[2]] if name == 'PRICE' else [d[0], 1, d[1]]) if d else np.inf for d in D[i]]; pick[name][i] = int(np.argmin(v))
    gain = lambda n, w: np.array([-D[i][j - 1][3 + w] if j else 0. for i, j in enumerate(pick[n])]); r = np.random.default_rng(seed); W = np.array([np.bincount(r.integers(0, len(seeds), len(seeds)), minlength=len(seeds)) for _ in range(4000)])
    def say(g): a = np.bincount(at, g, len(seeds)); n = np.bincount(at, minlength=len(seeds)); m = W @ a / np.maximum(W @ n, 1); return g.mean(), *np.percentile(m, [2.5, 97.5])
    pct = lambda v: f'{100 * v[0] / PACE:+.2f}% [{100 * v[1] / PACE:+.2f}, {100 * v[2] / PACE:+.2f}]'; times = lambda v: '%.2f [%.2f, %.2f]' % tuple(np.exp(T * LOCKS * x) for x in v)
    print(f'T {T}: {len(R)} boards of {len(seeds)} seeds, {np.mean([len(r[1]) > 1 for r in R]):.0%} with a choice; spread of the cost of the first lock: luck off {np.mean([x[0][2].var() for _, s, x in R if len(s) > 1]) ** .5:.2f}, luck in {np.mean([x[0][3].var() for _, s, x in R if len(s) > 1]) ** .5:.2f} rows')
    for n in pick: a, b = say(gain(n, 0)), say(gain(n, 1)); print(f'  {n:5} another lock on {np.mean(pick[n] > 0):5.1%}: saves {pct(a)} on average, {pct(b)} in lucky games = {times(b)} times')
    d = say(gain('PRICE', 1) - gain('MEAN', 1)); print(f'  PRICE over MEAN in lucky games {pct(d)} = {times(d)} times; other lock on {np.mean(pick["PRICE"] != pick["MEAN"]):.1%}'); return d
if __name__ == '__main__': study(read(sys.argv[2:]), float(sys.argv[1]))
