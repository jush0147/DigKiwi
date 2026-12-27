"""WRONG INPUT, kept as a record: the costs of the benchmark have the luck taken off, so the price of lucky games below is not that price. See step nine of PLAN.md.
risky.py DIR OLD NEW     After the fact: what the choices are worth in the lucky games that make a record. In those every row of cost c counts as exp(-T c) (T = 2.05 a row for 161, 2.6 for 156:
the tilt that turns 183 pieces into the target with the measured spread of 4.75), so a lock is priced -log(mean(exp(-T c)))/T over the 48 measured futures instead of their mean.
A choice made from other futures by the mean, and one made by that price, are both graded by both; the times a record is likelier are exp(T x saved x 140 locks)."""
import sys, os, numpy as np, contextlib, io
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'more_futures.py')).read(); exec(src[:src.index("print(len(both)")])
def price(x, T): return x.mean() if T == 0 else -np.log(np.mean(np.exp(-T * (x - x.mean())))) / T + x.mean()
full = {b: [j for j in range(len(B[b][0])) if len(B[b][1][j]) == 48 and np.isfinite(E[b][j, 0])] for b in both}
def choose(T):          # the lock picked by a price learned on the other walks from the own rating and the price on the 72 futures of the cheap follower
    Y = {b: np.array([price(B[b][1][j], T) for j in full[b]]) for b in both}; Q = {b: np.array([price(E[b][j], T) for j in full[b]]) for b in both}; out = {}
    for f in range(5):
        P = []
        for c in range(3):
            z = np.array([(B[b][0][j], Y[b][i] - Y[b][0], Q[b][i] - Q[b][0]) for m in np.flatnonzero(fold != f) for b in [keys[m]] if b in both and full[b] and full[b][0] == 0 for i, j in enumerate(full[b]) if j and slow.cls(B[b][0][j]) == c]); P.append(np.linalg.lstsq(np.c_[z[:, 0], z[:, 2], np.ones(len(z))], z[:, 1], rcond=None)[0])
        for m in np.flatnonzero(fold == f):
            b = keys[m]
            if b in both and full[b] and full[b][0] == 0: v = [0. if j == 0 else P[slow.cls(B[b][0][j])] @ [B[b][0][j], Q[b][i] - Q[b][0], 1] for i, j in enumerate(full[b])]; out[b] = full[b][int(np.argmin(v))]
    return out
def worth(C, T, D=None): return np.array([price(B[b][1][D[b] if D else 0], T) - price(B[b][1][C[b]], T) if b in C else 0. for b in keys])
fmt = lambda v, n=3: f'{v[0]:+.{n}f} [{v[1]:+.{n}f}, {v[2]:+.{n}f}]'
raw = lambda g: np.array(w.ratio(g, np.ones(len(g)), at, k, R)); mean = choose(0.)
v = np.array([np.var(B[b][1][0]) for b in keys if len(B[b][1][0]) == 48]); print(f'spread of a lock over eight more locks: sd {np.sqrt(v.mean()):.2f} rows')
for T, t in ((2.05, 161), (2.6, 156)):
    risky = choose(T); print(f'target {t}, T {T}'); a, b2 = raw(worth(mean, 0)), raw(worth(mean, T)); print(f'   picked by the mean: saves {fmt(a * 100 / w.PACE, 2)}% on average, {fmt(b2 * 100 / w.PACE, 2)}% in lucky games, kept {b2[0] / a[0]:.2f}; record {" to ".join(f"{np.exp(T * 140 * x):.2f}" for x in b2[1:])}, middle {np.exp(T * 140 * b2[0]):.2f} times')
    a, b2, d = raw(worth(risky, 0)), raw(worth(risky, T)), raw(worth(risky, T, mean)); print(f'   picked by the price: saves {fmt(a * 100 / w.PACE, 2)}% on average, {fmt(b2 * 100 / w.PACE, 2)}% in lucky games; more than the mean {fmt(d * 100 / w.PACE, 2)}%, record {np.exp(T * 140 * d[0]):.2f} [{np.exp(T * 140 * d[1]):.2f}, {np.exp(T * 140 * d[2]):.2f}] times; other lock than the mean {100 * np.mean([risky[b] != mean[b] for b in risky]):.1f}% of boards with a choice')
