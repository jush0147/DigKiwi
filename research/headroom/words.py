"""words.py MEASURED WORDS..   Grade other judges on the boards of `headroom`. MEASURED: lines of `headroom` (seed,lock,sec,k;word,cost,..;..).
WORDS: lines of `headroom_words` or of any tool with the same form (seed, lock, name=word,word,..). A judge takes the lock it likes best among the
measured ones; what that saves against V2 Wide's own lock is the difference of their measured costs in the same futures. The judge never saw those
futures, so nothing has to be corrected. A hopeless lock was measured in twelve futures only, which makes it look slightly worse than it is."""
import sys, numpy as np
PACE = .535; RATE = 183.2                                       # rows a lock; pieces per 100 rows
def measured(path):
    B = {}
    for l in open(path):
        h, *locks = l.strip().split(';'); s, t = h.split(',')[:2]; v = [x.split(',') for x in locks]
        B[s, int(t)] = [float(x[0]) for x in v], [np.array(x[1:], float) / 1000 for x in v]
    return B
def words(paths):
    W = {}
    for p in paths:
        for l in open(p):
            s, t, *x = l.rstrip('\n').split('\t'); W[s, int(t)] = {k: np.array(v.split(','), float) for k, v in (y.split('=') for y in x)}
    return W
def weigh(names, n=10000):
    _, at = np.unique(names, return_inverse=True); k = at.max() + 1; return at, k, np.random.default_rng(1).multinomial(k, np.ones(k) / k, n)
def ratio(a, b, at, k, R):
    """Sum of a over sum of b, with a 95% interval over whole walks."""
    r = (R @ np.bincount(at, a, k)) / (R @ np.bincount(at, b, k)); return a.sum() / b.sum(), *np.percentile(r, [2.5, 97.5])
if __name__ == '__main__':
    B = measured(sys.argv[1]); W = words(sys.argv[2:]); lone = {b for b in B if len(B[b][0]) < 2}
    gone = [b for b in B if b not in W and b not in lone]; keys = [b for b in B if b in W or b in lone]
    print(len(B), 'boards,', len(lone), 'with one lock only,', len(gone), 'not judged')
    at, k, R = weigh([b[0] for b in keys]); one = np.ones(len(keys)); names = list(next(iter(W.values())))
    gap = lambda b, j: (lambda c: c[0][:len(c[j])] - c[j])(B[b][1])
    print(f'\n{"judge":10} {"other lock":>10} {"saves, % of the pace":>26} {"pieces per 100 rows":>22} {"rows for each change":>26}')
    for n in names:
        if n == 'sd': continue
        pick = [int(np.nanargmin(W[b][n])) if b in W else 0 for b in keys]; g = np.array([gap(b, j).mean() if j else 0. for b, j in zip(keys, pick)]); c = np.array([j > 0 for j in pick], float)
        v = np.array(ratio(g, one, at, k, R)) * 100 / PACE; pc = RATE * (1 - 1 / (1 + v / 100)); e = ratio(g, c, at, k, R) if c.sum() > 5 else (np.nan,) * 3
        print(f'{n:10} {100 * c.mean():9.1f}% {v[0]:+10.2f} [{v[1]:+.2f}, {v[2]:+.2f}] {pc[0]:+8.2f} [{pc[1]:+.2f}, {pc[2]:+.2f}] {e[0]:+10.3f} [{e[1]:+.3f}, {e[2]:+.3f}]')
    # How far the words are from the measured gaps, for locks that were measured in full: gap = b (word - own word) + bias; noise taken off.
    P = [(b, j) for b in keys if b in W for j in range(1, len(B[b][0])) if len(B[b][1][j]) == len(B[b][1][0])]; at, k, R = weigh([b[0] for b, _ in P], 2000)
    d = [-gap(b, j) for b, j in P]; y = np.array([x.mean() for x in d]); noise = np.array([x.var(ddof=1) / len(x) for x in d]); own = np.array([B[b][0][j] for b, j in P])
    print(f'\n{len(P)} locks measured in full. The spread of the true gap around b x word, in rows (the noise of the futures is taken off)')
    for lo, hi in ((0, .1), (.1, .3), (.3, 1.01)):
        m = (own >= lo) & (own < hi); print(f' own word {lo} to {hi}: {m.sum()} locks, noise {noise[m].mean() ** .5:.3f}, true gap {y[m].mean():+.3f}')
        for n in names:
            if n == 'sd': continue
            x = np.array([W[b][n][j] - W[b][n][0] for b, j in P]); u = m & np.isfinite(x); b = (x[u] * y[u]).sum() / (x[u] ** 2).sum(); e = ((y[u] - b * x[u]) ** 2 - noise[u]).mean(); f = ((y[u] - x[u]) ** 2 - noise[u]).mean()
            print(f'   {n:10} b {b:+.2f}, spread {max(e, 0) ** .5:.3f}, with b = 1 {max(f, 0) ** .5:.3f}, corr {np.corrcoef(x[u], y[u])[0, 1]:+.3f}')
