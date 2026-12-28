"""wish_race.py BOARDS DIR     Do the search's own imagined futures save the slow lucky player some of its plays? The race of `price_race.py`, with the prior of every lock a line in more than
V2 Wide's word: also in the mean and in the lucky price of the futures imagined by the narrowed search (`wish_probe`, SAID; DIR as in `lucky_wish.py`), all against that search's best lock, which
is then the first lock. WORD: the shipped search's word alone, as the player on the console has it. OWN: the narrowed search's word alone. BOTH: its word and its imagined futures. All are
priced against the lock of the shipped player, on seeds that the lines were not learned from."""
import sys, glob, os, numpy as np
sys.argv, (boards, folder) = [sys.argv[0], os.environ.get('TILT', '1.67'), sys.argv[1]], sys.argv[1:3]
import price_race as Q; from lucky import price; from multiprocessing import Pool
T, cls = Q.T, Q.cls
rows = lambda kind, f: {tuple(v[:2]): v[2:] for v in (l.rstrip('\n').split('\t') for f_ in glob.glob(folder + kind) for l in open(f_))}
W, O = rows('/*.tsv', 0), rows('/*.said', 0); key = [tuple(l.split('\t', 2)[:2]) for l in open(boards)]; assert len(key) == len(Q.R)
def table(kind):
    """Per board: the order of the locks in the original table, the lines' inputs, the futures."""
    out = []
    for k, (_, s, x) in zip(key, Q.R):
        if len(s) < 2 or k not in O: out.append(None); continue
        if kind == 'WORD': o = list(range(len(s))); X = np.c_[s, np.ones(len(s))]
        else:
            w = [np.array(v.split(','), float) / 1000 for v in W[k]]; own = np.array(O[k][0].split(','), float); own -= own.min(); o = [j for j in np.argsort(own, kind='stable') if own[j] <= 1 and len(x[j][2]) == 48 and len(x[j][0]) == 48]; b = o[0]
            X = np.c_[own[o], np.ones(len(o))]
            if kind == 'BOTH': X = np.c_[X, [w[j].mean() - w[b].mean() for j in o], [price(w[j], T) - price(w[b], T) for j in o]]
        out.append((o, X, [x[j] for j in o]))
    return out
def learn(I, D):
    out = []
    for c in range(3):
        X, y, m, N, n = [], [], [], [], []
        for d in (D[i] for i in I if D[i]):
            for z, x in list(zip(d[1], d[2]))[1:]:
                if cls(z[0]) != c or len(x[2]) < 12: continue
                a, e = Q.signals(x, d[2][0]); k = len(x[2]); X.append(z); m.append(a); N.append(e.T @ e / (len(e) - 1)); n.append(len(e)); y.append(Q.soft(x[3], d[2][0][3][:k], T)[0])
        X, y, m, N, n = map(np.array, (X, y, m, N, n)); b = np.linalg.lstsq(X, np.c_[y, m], rcond=None)[0]; r = np.c_[y, m] - X @ b
        V = r.T @ r / len(r); V[1:, 1:] -= (N / n[:, None, None]).mean(0); e, U = np.linalg.eigh(V[1:, 1:]); out.append((b, V[0, 1:].copy(), U @ np.diag(np.maximum(e, 1e-4)) @ U.T, N.mean(0), V[0, 0]))
    return out
def spend(P, X, x, most, cap, least, step, weight):
    K = len(X); p = [P[cls(z[0])] for z in X]; L = np.array([z @ q[0] for z, q in zip(X, p)]); L[0] = 0; mean = L[:, 0].copy(); N = [q[3] for q in p]; seen = [0] * K; plays = 0; top = [min(most, len(x[j][0])) for j in range(K)]
    told = lambda j, n: p[j][1] @ np.linalg.solve(p[j][2] + N[j] / n, p[j][1]) if n else 0.
    while True:
        best = (least, 0, 0)
        for j in range(1, K):
            n = seen[j]; new = step + max(0, n + step - seen[0])
            if n + step > min(top[j], top[0]) or plays + new > cap: continue
            d = max(told(j, n + step) - told(j, n), 1e-12) ** .5; other = min(mean[i] for i in range(K) if i != j); w = d * Q.tail(abs(mean[j] - other) / d) / new
            if w > best[0]: best = (w, j, new)
        _, j, new = best
        if j == 0: return int(np.argmin(mean)), plays
        n = seen[j] = seen[j] + step; seen[0] = max(seen[0], n); plays += new; b, g, V, one = p[j][:4]
        a, e = Q.signals([x[j][0][:n], x[j][1][:n]], [x[0][0][:n], x[0][1][:n]]); N[j] = (weight * one + e.T @ e) / (weight - 1 + n); mean[j] = L[j, 0] + g @ np.linalg.solve(V + N[j] / n, a - L[j, 1:])
TABLES = {k: table(k) for k in ('WORD', 'OWN', 'BOTH')}
def fold(a):
    f, kind, cap, least, step = a; D = TABLES[kind]; P = learn(np.flatnonzero(Q.at % 5 != f), D); out = []
    for i in np.flatnonzero(Q.at % 5 == f):
        if D[i] is None: out.append((i, 0, 0)); continue
        j, u = spend(P, D[i][1], D[i][2], 48, cap, least, step, 12); out.append((i, D[i][0][j], u))
    return out
if __name__ == '__main__':
    ways = [('WORD', 150, 1e-5, 6), ('WORD', 150, 3e-5, 6), ('WORD', 150, 6e-5, 6), ('OWN', 150, 1e-5, 6)] + [('BOTH', 150, l, 6) for l in (1e-5, 2e-5, 3e-5, 6e-5, 1e-4)]; base = None
    with Pool(4) as p: got = p.map(fold, [(f,) + w for w in ways for f in range(5)], 1)
    for q, w in enumerate(ways):
        pick, u = np.zeros(len(Q.R), int), 0
        for part in got[5 * q:5 * q + 5]:
            for i, j, n in part: pick[i] = j; u += n
        m, l = Q.worth(pick); base = l if base is None else base
        print(f'{w[0]:4} least {w[2]:g}: {u / len(Q.R):5.1f} plays a board, another lock on {np.mean(pick > 0):5.1%}, saves {Q.say(m)} on average, {Q.say(l)} in lucky games, against the first {Q.say(l - base)}', flush=True)
