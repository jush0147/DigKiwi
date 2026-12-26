"""headroom.py FILE..   What V2 Wide loses by its next lock alone, from the output of `headroom`. Written before the data; `test` runs it on made-up boards.
The gap of another lock to V2 Wide's own is taken as a line in V2 Wide's word plus tau * noise, in three classes of that word, fitted without the noise of the futures.
Floor: a lock is chosen by that prior and three quarters of the futures and priced on the rest, so the choice never pays for its own luck.
Model: what a perfect choice would win if the gaps are as fitted."""
import sys, numpy as np
PACE, RATE, CUT = .54, 185.22, (.1, .4)                # rows and pieces a lock, for pieces per 100 rows; classes of V2 Wide's word
def read(files):
    B = []
    for l in (l.strip() for f in files for l in open(f)):
        h, *c = l.split(';'); s, t, sec, k = h.split(','); c = [np.array(x.split(','), float) for x in c]
        if len(c) == int(k) and len({len(x) for x in c} - {13}) <= 1: B.append((s, float(sec), [x[0] for x in c], [x[1:] / 1000 for x in c]))
    return B
def fit(B):
    """Mean and variance of the true gaps, and the noise of one future, by class."""
    P = []
    for K in range(3):
        d = [b[3][i] - b[3][0][:len(b[3][i])] for b in B for i in range(1, len(b[3])) if np.searchsorted(CUT, b[2][i], 'right') == K]
        n = np.array([len(x) for x in d]); s = np.array([x.sum() for x in d]); q = np.array([(x ** 2).sum() for x in d]); v = np.array([x.var(ddof=1) for x in d])
        w = np.array([b[2][i] for b in B for i in range(1, len(b[3])) if np.searchsorted(CUT, b[2][i], 'right') == K]); L = np.polyfit(w, s / n, 1); m = np.polyval(L, w)
        P.append((L, max((((s ** 2 - q) / n / (n - 1)) - m ** 2).mean(), 1e-6), v.mean(), m.mean()))
    return P
def gain(b, P, n, F):
    """Over four folds: V2 Wide's cost less that of the chosen lock, on the fold left out; and how often another lock was chosen."""
    full = [i for i in range(1, len(b[3])) if len(b[3][i]) == F]; g = []; sw = []
    for k in range(4) if full else ():
        out = np.arange(F) % 4 == k; use = np.flatnonzero(~out)[:n]; best = (0., 0)
        for i in full:
            L, t, v, _ = P[np.searchsorted(CUT, b[2][i], 'right')]; m = L[0] * b[2][i] + L[1]; d = b[3][i] - b[3][0]; w = t / (t + v / len(use)); best = min(best, (w * d[use].mean() + (1 - w) * m, i))
        i = best[1]; g.append((b[3][0][out] - b[3][i][out]).mean()); sw.append(i > 0)
    return (np.mean(g), np.mean(sw)) if g else (0., 0.)
def model(B, P, rng):
    out = []
    for b in B:
        if len(b[3]) < 2: out.append(0.); continue
        p = [P[np.searchsorted(CUT, s, 'right')] for s in b[2][1:]]; z = rng.normal(size=(200, len(p))); out.append(-np.minimum(0, np.array([x[0][0] * s + x[0][1] for x, s in zip(p, b[2][1:])]) + z * np.sqrt([x[1] for x in p])).min(1).mean())
    return np.mean(out)
def report(B, F, boot=200):
    rng = np.random.default_rng(1); names, at = np.unique([b[0] for b in B], return_inverse=True); k = len(names); c = np.bincount(at, minlength=k); W = rng.multinomial(k, np.ones(k) / k, 10000)
    pc = lambda x: RATE * (1 - 1 / (1 + x / 100))
    def say(name, m, lo, hi): print(f'{name}: {m:+.2f}% [{lo:+.2f}, {hi:+.2f}] of the pace, {pc(m):+.2f} [{pc(lo):+.2f}, {pc(hi):+.2f}] pieces per 100 rows')
    print(len(B), 'boards', k, 'walks', F, 'futures;', f'{np.mean([len(b[3]) for b in B]):.2f} locks tried, one only on {np.mean([len(b[3]) == 1 for b in B]):.1%}; {np.mean([b[1] for b in B]):.0f} s a board')
    for K, (_, t, v, m) in enumerate(fit(B)): print(f'  said {("under .1", ".1 to .4", "over .4")[K]}: true gap {m:+.3f} rows, spread {t ** .5:.3f}, noise of one future {v ** .5:.2f}')
    folds = [at % 5 == j for j in range(5)]; Ps = [fit([b for b, o in zip(B, f) if not o]) for f in folds]    # the prior never sees the walk it is used on
    for n in (4, 12, 24, F * 3 // 4):
        r = np.array([gain(b, Ps[a % 5], n, F) for b, a in zip(B, at)]); x = (W @ np.bincount(at, r[:, 0], k)) / (W @ c); s = 100 / PACE
        say(f'  floor, chosen on {n:2d} futures, another lock {r[:, 1].mean():.1%}', r[:, 0].mean() * s, *(np.percentile(x, [2.5, 97.5]) * s))
    groups = [[b for b, a in zip(B, at) if a == j] for j in range(k)]; M = []
    for _ in range(boot):
        S = [b for j in rng.integers(0, k, k) for b in groups[j]]; M.append(model(S, fit(S), rng))
    say('  model, a perfect choice', model(B, fit(B), rng) * 100 / PACE, *(np.percentile(M, [2.5, 97.5]) * 100 / PACE))
if sys.argv[1] == 'test':
    rng = np.random.default_rng(int(sys.argv[2]))
    for scale, heavy in ((0, 0), (.06, 0), (.06, 1)):  # true gaps of the other locks: said + an error of this size, for the last one with fat tails
        B = []; T = []
        for i in range(3000):
            k = rng.integers(1, 6); said = np.r_[0, np.sort(rng.exponential(.25, k - 1))]; e = rng.standard_t(3, k) / 3 ** .5 if heavy else rng.normal(size=k); true = said + scale * e * np.r_[0, np.ones(k - 1)]
            c = true[:, None] + rng.normal(5, .6, 48) + rng.normal(0, .25, (k, 48)); d = c[:, :12] - c[0, :12]; m = d.mean(1); bad = (m > .35) & (m > 3 * d.std(1, ddof=1) / 12 ** .5)
            B.append((str(i // 40), 1., list(said), [x[:12] if y else x for x, y in zip(c, bad)])); T.append(true[0] - true.min())
        print('truth', f'{np.mean(T) * 100 / PACE:.2f}%', '(fat tails)' * heavy); report(B, 48, 40)
else:
    B = read(sys.argv[1:]); report(B, max(len(b[3][0]) for b in B))
