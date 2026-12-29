"""cap.py T FILE..  |  cap.py test SEED     The room in the next lock of a lucky game, from `lucky_boards` (#271): how far the lock V2 Wide plays is from the best of its locks at the cost of lucky games,
-log(mean(exp(-T c)))/T over futures it was not chosen by. The best of noisy costs looks too good by an amount that falls about as 1/futures: read with 48, 24 and 12 it is taken off, as in `halves.py` (#212)."""
import sys, gzip, numpy as np
PACE, LOCKS = .535, 128
def price(x, T): return -np.log(np.exp(-T * x).mean(-1)) / T if T else x.mean(-1)
def parts(X, T):
    """X: locks x futures, V2 Wide's own lock first. Best over all, halves, quarters, chosen on three quarters and priced on the last, chosen on one half and priced on the other."""
    n = X.shape[1]; X = X - X[0].mean(); q = np.arange(n) % 4; g = lambda s: (lambda p: p[0] - p)(price(X[:, s], T)); cut = [g(q == k) for k in range(4)]; no = [g(q != k) for k in range(4)]
    two = [(g((q == i) | (q == j)), g((q != i) & (q != j))) for i in range(4) for j in range(i)]
    return g(q >= 0).max(), np.mean([a.max() for a, _ in two] + [b.max() for _, b in two]), np.mean([c.max() for c in cut]), np.mean([c[np.argmax(o)] for c, o in zip(cut, no)]), np.mean([b[np.argmax(a)] for a, b in two] + [a[np.argmax(b)] for a, b in two])
def four(P): a, h, q, f, e = np.moveaxis(np.asarray(P), -1, 0); return np.stack([a, 2 * a - h, (8 * a - 6 * h + q) / 3, f, e], -1)
NAMES = ('48 futures as they are (too high)', 'corrected', 'corrected twice', 'chosen on 36, priced on 12 (too low)', 'chosen on 24, priced on 24 (too low)')
def read(files, col):
    B = []
    for f in files:
        for l in gzip.open(f, 'rt') if f.endswith('.gz') else open(f):
            v = l.rstrip('\n').split('\t'); L = [x.split(';') for x in v[4:]]
            if not all(len(x) == 5 for x in L): continue
            C = [np.array([float(y) for y in x[1 + col].split(',')]) / 1000 for x in L if x[1 + col]]; F = max(map(len, C), default=0); B.append((v[0], np.array([c for c in C if len(c) == F]) if len(C) > 1 and len(C[0]) == F else None))
    return B
def show(B, T, seed=1):
    X = np.array([four(parts(b, T)) if b is not None and len(b) > 1 else np.zeros(5) for _, b in B]) / PACE * 100; s, at = np.unique([b[0] for b in B], return_inverse=True); k = len(s); W = np.random.default_rng(seed).multinomial(k, np.ones(k) / k, 10000); n = W @ np.bincount(at, minlength=k)
    print(f'T {T}: {len(B)} boards of {k} seeds, {np.mean([b is not None and len(b) > 1 for _, b in B]):.0%} with a choice')
    for i, m in enumerate(NAMES):
        lo, hi = np.percentile(W @ np.bincount(at, X[:, i], k) / n, [2.5, 97.5]); f = lambda v: np.exp(T * PACE * v / 100 * LOCKS); print(f'  {m:38} {X[:, i].mean():+.2f}% [{lo:+.2f}, {hi:+.2f}]' + (f'   x{f(X[:, i].mean()):.1f} [{f(lo):.1f}, {f(hi):.1f}]' if T else ''))
    return X
def made(r, T, other, n=6000, noise=.42, luck=.45):
    """Boards with known prices: shared luck, a gap for every lock, noise of its own, and locks that catch luck better than others."""
    P, true = [], []
    for _ in range(n):
        k = r.integers(1, 6); w = np.r_[0, np.sort(r.exponential(.3, k - 1))]; mean = w + other * r.normal(size=k) * np.r_[0, np.ones(k - 1)]; own = noise * np.exp(.15 * r.normal(size=k)); p = mean - T * own ** 2 / 2; true.append(p[0] - p.min())
        P.append(four(parts(mean[:, None] + luck * r.normal(size=48) + own[:, None] * r.normal(size=(k, 48)), T)) if k > 1 else np.zeros(5))
    return np.mean(true) / PACE * 100, np.mean(P, 0) / PACE * 100
if __name__ == '__main__':
    if sys.argv[1] == 'test':
        r = np.random.default_rng(int(sys.argv[2])); print('truth |', ' | '.join(NAMES))
        for T in (0, 1.2, 1.67):
            for other in (0, .06, .12): t, p = made(r, T, other); print(f'T {T} other {other}: {t:.2f} | ' + ' '.join(f'{v:.2f}' for v in p))
    else: T = float(sys.argv[1]); show(read(sys.argv[2:], 3 if T else 2), T)
