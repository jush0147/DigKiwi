"""curve.py T FILE..     What more thinking would bring in lucky games. A lock is picked by V2 Wide's word, the cheap follower's 48 futures and N futures of the strong follower (V2 Wide of twelve futures, eight locks),
weighed by a line learned on four fifths of the seeds, and priced on strong futures nobody saw: the last twelve, then every other quarter in turn. N = 0 is about what V2 Wide 48 Luck does now."""
import sys, numpy as np, gzip
from cap import PACE, LOCKS, price
T = float(sys.argv[1]); B = []
for f in sys.argv[2:]:
    for l in gzip.open(f, 'rt'):
        v = l.rstrip('\n').split('\t'); L = [x.split(';') for x in v[4:]]
        if not all(len(x) == 5 for x in L): continue
        a = lambda s: np.array([float(y) for y in s.split(',')]) / 1000 if s else np.zeros(0)
        B.append((v[0], [(float(x[0]), a(x[1]), a(x[2]), a(x[4])) for x in L]))
s, at = np.unique([b[0] for b in B], return_inverse=True); W = np.random.default_rng(1).multinomial(len(s), np.ones(len(s)) / len(s), 4000); n = W @ np.bincount(at, minlength=len(s)); cls = lambda w: int(w >= .1) + int(w >= .4)
def rows(N, k):
    """Per board, per other lock: word, features, the truth on quarter k; futures of the other quarters, N of them, may be seen."""
    q = np.arange(48) % 4; see = np.flatnonzero(q != k)[:N]; true = q == k; D = []
    for _, L in B:
        o = L[0]; ok = len(o[1]) == 48 and len(o[3]) == 48; D.append([(x[0], [1, x[0], x[1].mean() - o[1].mean(), price(x[2], T) - price(o[2], T)] + ([price(x[3][see], T) - price(o[3][see], T)] if N else []), price(x[3][true], T) - price(o[3][true], T)) if ok and len(x[1]) == 48 and len(x[3]) == 48 else None for x in L[1:]])
    return D
for N in (0, 6, 12, 24, 36):
    G = np.zeros(len(B)); other = 0.
    for k in range(4):
        D = rows(N, k)
        for f in range(5):
            C = []
            for c in range(3): z = [d for i in np.flatnonzero(at % 5 != f) for d in D[i] if d and cls(d[0]) == c]; C.append(np.linalg.lstsq(np.array([d[1] for d in z]), np.array([d[2] for d in z]), rcond=None)[0])
            for i in np.flatnonzero(at % 5 == f):
                v = [0.] + [C[cls(d[0])] @ d[1] if d else np.inf for d in D[i]]; j = int(np.argmin(v)); G[i] -= D[i][j - 1][2] / 4 if j else 0.; other += (j > 0) / 4
    y = G * 100 / PACE; lo, hi = np.percentile(W @ np.bincount(at, y, len(s)) / n, [2.5, 97.5]); f = lambda v: np.exp(T * PACE * v / 100 * LOCKS)
    print(f'T {T}, {N:2} strong futures: another lock on {other / len(B):.1%}, saves {y.mean():+.2f}% [{lo:+.2f}, {hi:+.2f}]   x{f(y.mean()):.1f} [{f(lo):.1f}, {f(hi):.1f}]')
