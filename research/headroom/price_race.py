"""price_race.py T FILE..     Can the slow player choose by the price of lucky games with few plays? On the boards of `lucky_boards`, whose cheap futures it may look at a few at a time.
Every lock but the first has two signals against the first through the same futures: the mean cost with the luck off, and the price -log(mean(exp(-T c)))/T with the luck in, each with the
noise of n futures (for the price: of its linear part). The true price is said to be normal around a line in V2 Wide's word, and so are the signals; the player of `Slowly` spends
its plays the same way with this posterior. Learned on four fifths of the seeds, priced on the other by the futures of V2 Wide's own kind."""
import sys, numpy as np, lucky as L
from multiprocessing import Pool
T = float(sys.argv[1]); R = L.read(sys.argv[2:]); PACE = L.PACE; seeds = sorted({r[0] for r in R}); at = np.array([seeds.index(r[0]) for r in R]); cls = L.cls
def soft(a, b, T):
    """The price of a against b and its linear part per future."""
    k = min(a.min(), b.min()); x, y = np.exp(-T * (a - k)), np.exp(-T * (b - k)); A, B = x.mean(), y.mean(); return -np.log(A / B) / T, -(x / A - y / B) / T
def signals(x, y):
    n = len(x[0]); d = x[0] - y[0][:n]; p, q = soft(x[1], y[1][:n], T); return np.array([d.mean(), p]), np.c_[d - d.mean(), q - q.mean()]
def learn(I, aim, own):
    """Per class: line of the aim, lines of the signals, their covariance with the aim, their own covariance, the noise of one future."""
    out = []
    for c in range(3):
        s, y, m, N, n = [], [], [], [], []
        for i in I:
            _, w, x = R[i]
            for j in range(1, len(w)):
                if cls(w[j]) != c or len(x[j][2]) < 12: continue
                a, e = signals(x[j], x[0]); k = len(x[j][2]); s.append(w[j]); m.append(a); N.append(e.T @ e / (len(e) - 1)); n.append(len(e))
                y.append(soft(x[j][3], x[0][3][:k], T)[0] if aim else (x[j][2] - x[0][2][:k]).mean())
        s, y, m, N, n = map(np.array, (s, y, m, N, n)); X = np.c_[s, np.ones(len(s))]; b = np.linalg.lstsq(X, np.c_[y, m], rcond=None)[0]; r = np.c_[y, m] - X @ b
        V = r.T @ r / len(r); V[1:, 1:] -= (N / n[:, None, None]).mean(0); g = V[0, 1:].copy(); W = V[1:, 1:]
        if not own: g[1] = 0; W = np.diag([W[0, 0], 1.])
        e, U = np.linalg.eigh(W); W = U @ np.diag(np.maximum(e, 1e-4)) @ U.T; out.append((b, g, W, np.median(N, 0) if False else N.mean(0)))
    return out
def tail(z): from_ = np.exp(-z * z / 2) / 2.5066282746; from math import erfc; return max(from_ - z * .5 * erfc(z / 2 ** .5), 0.)
def spend(P, s, x, most, cap, least, step, own, weight):
    K = len(s); p = [P[cls(v)] for v in s]; mean = np.array([0.] + [p[j][0][0, 0] * s[j] + p[j][0][1, 0] for j in range(1, K)]); N = [q[3] for q in p]; seen = [0] * K; plays = 0; top = [min(most, len(x[j][0])) for j in range(K)]
    told = lambda j, n: p[j][1] @ np.linalg.solve(p[j][2] + (N[j] if own else np.diag(np.diag(N[j]))) / n, p[j][1]) if n else 0.
    while True:
        best = (least, 0, 0)
        for j in range(1, K):
            n = seen[j]; new = step + max(0, n + step - seen[0])
            if n + step > top[j] or plays + new > cap: continue
            d = max(told(j, n + step) - told(j, n), 1e-12) ** .5; other = min(mean[i] for i in range(K) if i != j); w = d * tail(abs(mean[j] - other) / d) / new
            if w > best[0]: best = (w, j, new)
        _, j, new = best
        if j == 0: break
        n = seen[j] = seen[j] + step; seen[0] = max(seen[0], n); plays += new; b, g, W, one = p[j]
        a, e = signals([x[j][0][:n], x[j][1][:n]], [x[0][0][:n], x[0][1][:n]]); S = e.T @ e; N[j] = (weight * one + S) / (weight - 1 + n); M = N[j] if own else np.diag(np.diag(N[j]))
        mean[j] = b[0, 0] * s[j] + b[1, 0] + g @ np.linalg.solve(W + M / n, a - b[0, 1:] * s[j] - b[1, 1:])
    return int(np.argmin(mean)), plays
def fold(a):
    f, aim, own, most, cap, least, step, weight = a; I = np.flatnonzero(at % 5 != f) if f >= 0 else np.arange(len(R)); P = learn(I, aim, own); out = []
    for i in np.flatnonzero(at % 5 == f):
        _, s, x = R[i]
        if len(s) < 2: out.append((i, 0, 0)); continue
        out.append((i,) + spend(P, s, x, most, cap, least, step, own, weight))
    return out
def worth(pick):
    m, l = np.zeros(len(R)), np.zeros(len(R))
    for i, j in enumerate(pick):
        if j: x = R[i][2]; k = len(x[j][2]); m[i] = (x[0][2][:k] - x[j][2]).mean(); l[i] = -soft(x[j][3], x[0][3][:k], T)[0]
    return m, l
r = np.random.default_rng(1); W = np.array([np.bincount(r.integers(0, len(seeds), len(seeds)), minlength=len(seeds)) for _ in range(4000)]); cnt = np.bincount(at, minlength=len(seeds))
def say(g): m = W @ np.bincount(at, g, len(seeds)) / (W @ cnt); return '%+.2f%% [%+.2f, %+.2f]' % tuple(100 * v / PACE for v in (g.mean(), *np.percentile(m, [2.5, 97.5])))
if __name__ == '__main__':
    ways = [('mean', 0, 0, 36, 80, 1e-6, 4, 6)] + [('price', 1, 1, 48, c, l, st, w) for c, l, st, w in ((150, 1e-5, 4, 12), (150, 3e-6, 4, 12), (150, 1e-5, 6, 12), (150, 1e-5, 4, 24))] + [('price', 1, 0, 48, 150, 1e-5, 4, 12), ('price', 0, 1, 48, 150, 1e-5, 4, 12)]
    with Pool(4) as p: got = p.map(fold, [(f,) + w[1:] for w in ways for f in range(5)], 1)
    base = None
    for q, w in enumerate(ways):
        pick, u = np.zeros(len(R), int), 0
        for part in got[5 * q:5 * q + 5]:
            for i, j, n in part: pick[i] = j; u += n
        m, l = worth(pick); base = l if base is None else base
        print(f'{w[0]:5} aim {w[1]} signals {1 + w[2]} step {w[6]} {w[3]:3} futures, {w[4]:3} plays, least {w[5]:g}, weight {w[7]:2}: {u / len(R):5.1f} plays a board, another lock on {np.mean(pick > 0):5.1%}, saves {say(m)} on average, {say(l)} in lucky games, against the first {say(l - base)}', flush=True)
