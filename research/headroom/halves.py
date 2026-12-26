"""halves.py FILE..   The room in the next lock without a model of how the gaps are spread. Written before any real data were seen.
Taking the lock with the best mean over n futures looks too good, by an amount that falls about as 1/n. The same boards read with n and with n/2 futures
give that amount, and it is taken off: 2 best(48) - best(24), the halves averaged. The plain best(48) is above the truth on average, and a lock chosen
on some futures and priced on the others is below it, whatever the spread. Hopeless locks (twelve futures only) are never the best.
Takes the output of `headroom` or `headroom_check`; `test SEED` runs it on made-up boards."""
import sys, os, tempfile, numpy as np
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'headroom.py')).read(); exec(src[:src.index("if sys.argv[1] == 'test'")])
def parts(b, F):
    """Best over all futures, over halves, over quarters (own cost less the best mean), and the honest pick: chosen on three quarters, priced on the last."""
    D = [b[3][0] - x for x in b[3][1:] if len(x) == F]
    if not D: return 0., 0., 0., 0.
    q = np.array([[x[np.arange(F) % 4 == k].mean() for k in range(4)] for x in D] + [[0.] * 4]); t = q.sum(1); one = q.max(0).mean()
    two = np.mean([(q[:, i] + q[:, j]).max() / 2 for i in range(4) for j in range(i)]); floor = np.mean([q[np.argmax(t - q[:, k]), k] for k in range(4)])
    return t.max() / 4, two, one, floor
def table(B): F = max(len(b[3][0]) for b in B); return np.array([parts(b, F) for b in B]) * 100 / PACE
NAMES = ('taken as it is (too high)', 'corrected', 'corrected twice', 'chosen and priced apart (too low)')
def four(x): a, h, q, f = np.moveaxis(x, -1, 0); return np.stack([a, 2 * a - h, (8 * a - 6 * h + q) / 3, f], -1)
def weigh(names, seed=1):
    _, at = np.unique(names, return_inverse=True); k = at.max() + 1; W = np.random.default_rng(seed).multinomial(k, np.ones(k) / k, 10000); return at, k, W
def show(B):
    X = four(table(B)); at, k, W = weigh([b[0] for b in B]); n = np.bincount(at, minlength=k); print(len(B), 'boards', k, 'walks'); pc = lambda x: RATE * (1 - 1 / (1 + x / 100))
    for i, name in enumerate(NAMES):
        v = (W @ np.bincount(at, X[:, i], k)) / (W @ n); m, lo, hi = X[:, i].mean(), *np.percentile(v, [2.5, 97.5]); print(f'  {name:36} {m:+.2f}% [{lo:+.2f}, {hi:+.2f}] of the pace, {pc(m):+.2f} [{pc(lo):+.2f}, {pc(hi):+.2f}] pieces per 100 rows')
    return X
def made(rng, kind, fat, other, n=3000, noise=.25):
    """Boards with known answers. `alone`: only the other locks are misjudged. `seen`: a player that sorts all locks by a noisy word."""
    B = []; T = []; er = lambda k: rng.standard_t(3, k) / 3 ** .5 if fat else rng.normal(size=k)
    for i in range(n):
        k = rng.integers(1, 6)
        if kind == 'alone': w = np.r_[0, np.sort(rng.exponential(.25, k - 1))]; true = w + other * er(k) * np.r_[0, np.ones(k - 1)]
        else: true = np.r_[0, rng.exponential(.25, k - 1)] + rng.normal(0, .02, k); w = true + other * er(k); o = np.argsort(w); true, w = true[o], w[o] - w.min(); true, w = true[w <= 1], w[w <= 1]; k = len(w)
        c = true[:, None] + rng.normal(5, .6, 48) + rng.normal(0, noise, (k, 48)); d = c[:, :12] - c[0, :12]; m = d.mean(1); bad = (m > .35) & (m > 3 * d.std(1, ddof=1) / 12 ** .5)
        B.append((str(i // 60), 1., list(w), [x[:12] if y else x for x, y in zip(c, bad)])); T.append(true[0] - true.min())
    return B, np.mean(T) * 100 / PACE
if __name__ == '__main__':
    if sys.argv[1] == 'test':
        rng = np.random.default_rng(int(sys.argv[2])); print('truth, frozen model |', ', '.join(NAMES))
        for noise in (.25, .42, .5):                        # the trial runs showed about .42 (0.6 rows in a paired gap)
            for kind, fat, other in (('alone', 0, 0), ('alone', 0, .06), ('alone', 1, .06), ('seen', 0, .02), ('seen', 0, .04), ('seen', 0, .07), ('seen', 1, .05), ('seen', 1, .1)):
                B, t = made(rng, kind, fat, other, noise=noise); old = model(B, fit(B), rng) * 100 / PACE; x = four(table(B)).mean(0); print(f'noise {noise} {kind:5} {"fat" if fat else "   "} {other:.2f}: {t:.2f} {old:.2f} | ' + ' '.join(f'{v:.2f}' for v in x))
    else:
        L = [l for f in sys.argv[1:] for l in open(f) if l.endswith('\n')]; t = tempfile.NamedTemporaryFile('w', delete=False); t.writelines(l.split('|')[0].strip() + '\n' for l in L); t.close(); B = read([t.name]); os.unlink(t.name); X = show(B)
        if '|' in L[0]:                                  # the check: what the lock of V2 Wide 48 Net really saves, no choice made on these futures
            assert len(B) == len(L); at, k, W = weigh([b[0] for b in B]); n = np.bincount(at, minlength=k); g = []
            for l in L: b = l.strip().split('|')[1].split(','); own = np.array(l.split('|')[0].split(';')[1].split(',')[1:], float); g.append((own - np.array(b[1:], float)).mean() / 10 / PACE if int(b[0]) else 0.)
            for name, x in (('known room', np.array(g)), ('corrected twice less known', X[:, 2] - g), ('priced apart less known', X[:, 3] - g)): v = (W @ np.bincount(at, x, k)) / (W @ n); print(f'  {name:36} {x.mean():+.2f}% [{np.percentile(v, 2.5):+.2f}, {np.percentile(v, 97.5):+.2f}]')
