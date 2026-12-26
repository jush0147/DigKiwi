"""ends.py MEASURED WORDS.. -- ENDS..   Is V2 Wide's word wrong because it plans as if it saw ahead, or because its net misprices where the plans end?
For a lock against V2 Wide's own, in rows:   D the measured gap (legal play from the start), S the word with nothing cut (best plan in each future, end
priced by the net), P the same plans with the end played on legally. So D - S = (P - S) + (D - P): the price of the end, and the price of seeing ahead.
ENDS: lines of `headroom_ends`. S and P come from the same futures, D from others. Every number has the noise of its futures taken off.
`test SEED` runs it on made-up gaps with known answers."""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import words as w
def ends(paths):
    E = {}
    for p in paths:
        for l in open(p):
            s, t, *x = l.rstrip('\n').split('\t'); E[s, int(t)] = np.array([[[np.nan] * 3 if y == '-' else [float(z) for z in y.split(',')] for y in r.split(';')] for r in x]) / 1000
    return E
class Line: pass
def lines(B, E, W):
    """One for each lock measured in full, against the own lock."""
    L = []
    for b in B:
        if b not in E: continue
        said, c = B[b]; X = E[b]; ok = np.isfinite(X[:, :, 0]).all(0)
        if ok.sum() < 24: continue
        for j in range(1, len(said)):
            if len(c[j]) < len(c[0]): continue
            x = Line(); x.walk, x.own, m, n = b[0], said[j], ok.sum(), len(c[0]); d = c[j] - c[0]; g = (X[j] - X[0])[ok]; x.D, x.nD = d.mean(), d.var(ddof=1) / n
            x.S, x.look, x.P = g.mean(0); v = lambda a: a.var(ddof=1) / m; x.nS, x.nP, x.nB, x.nl, x.nBl = v(g[:, 0]), v(g[:, 2]), v(g[:, 2] - g[:, 0]), v(g[:, 1]), v(g[:, 1] - g[:, 0])
            x.S9 = W[b]['a384'][j] - W[b]['a384'][0] if W else x.S; L.append(x)
    return L
def split(L, R=4000):
    a = lambda n: np.array([getattr(x, n) for x in L]); D, S, P, look, S9 = map(a, ('D', 'S', 'P', 'look', 'S9')); nD, nS, nP, nB, nl, nBl = map(a, ('nD', 'nS', 'nP', 'nB', 'nl', 'nBl'))
    # mean squares: all of the word's error, the end's part, the part of seeing ahead, and twice their product
    M = np.stack([(D - S) ** 2 - nD - nS, (P - S) ** 2 - nB, (D - P) ** 2 - nD - nP, (look - S) ** 2 - nBl, (D - look) ** 2 - nD - nl], 1)
    at, k, W = w.weigh(a('walk'), R); own = a('own'); n9 = nS / 8
    for lo, hi in ((0, .1), (.1, .3), (0, .3), (.3, 1.01)):
        m = (own >= lo) & (own < hi); n = np.bincount(at[m], minlength=k); mean = lambda x: (x[m].mean(), (W @ np.bincount(at[m], x[m], k)) / (W @ n))
        show = lambda x, f=1: '%+.4f [%+.4f, %+.4f]' % (x[0] * f, *np.percentile(x[1] * f, [2.5, 97.5])); q = [mean(M[:, i]) for i in range(5)]; cross = (q[0][0] - q[1][0] - q[2][0], q[0][1] - q[1][1] - q[2][1]); div = lambda x, y: (x[0] / y[0], x[1] / y[1])
        print(f' own word {lo} to {hi}: {m.sum()} locks. Squared error of the word, rows^2'); print('   all            ', show(q[0])); print('   end mispriced  ', show(q[1]), ' share', show(div(q[1], q[0])))
        print('   seeing ahead   ', show(q[2]), ' share', show(div(q[2], q[0]))); print('   both together  ', show(cross), ' share', show(div(cross, q[0]))); print('   (look for played: end', show(q[3]), ' ahead', show(q[4]) + ')')
        # how much of a gap in the word is left: slopes on the word of 384 futures (other dice), and of D on both S and P - S, the noise of P - S taken off
        s2 = mean(S9 ** 2 - n9); print('   a gap of 1 in the word is really: with the end played', show(div(mean(P * S9), s2)), '  in the measured games', show(div(mean(D * S9), s2)))
        e = P - S; c = [mean(S9 * S9 - n9), mean(S9 * e), mean(e * e - nB), mean(D * S9), mean(D * e)]; det = lambda i: c[0][i] * c[2][i] - c[1][i] ** 2
        print('   measured = b0 word + b1 (played - word):  b0', show(tuple((c[2][i] * c[3][i] - c[1][i] * c[4][i]) / det(i) for i in (0, 1))), '  b1', show(tuple((c[0][i] * c[4][i] - c[1][i] * c[3][i]) / det(i) for i in (0, 1))))
def grade(B, E, W):
    """Take the lock with the best a384 + lam (played - net). The value for endless futures: with n, n/2 and n/4 futures the loss by noise falls about as 1/n."""
    keys = list(B); at, k, R = w.weigh([b[0] for b in keys]); one = np.ones(len(keys)); F = max(x.shape[1] for x in E.values())
    def value(col, lam, sub, base):
        g = np.zeros(len(keys))
        for i, b in enumerate(keys):
            if b not in E: continue
            X = E[b]; v = []
            for s in sub:
                x = X[:, s]; word = (W[b]['a384'] if base else np.nanmean(x[:, :, 0], 1)) + lam * np.nanmean(x[:, :, col] - x[:, :, 0], 1); j = int(np.nanargmin(word)); c = B[b][1]; v.append((c[0][:len(c[j])] - c[j]).mean() if j else 0.)
            g[i] = np.mean(v)
        return g
    out = lambda g: '%+.2f%% [%+.2f, %+.2f]' % tuple(np.array(w.ratio(g, one, at, k, R)) * 100 / w.PACE); f = np.arange(F); all_, two, four = [f], [f[f % 2 == i] for i in (0, 1)], [f[f % 4 == i] for i in range(4)]
    print('\nWhat picking by it saves, % of the pace')
    for name, col in (('looked', 1), ('played', 2)):
        for lam in (.25, .5, .75, 1.): a, h, q = (value(col, lam, s, True) for s in (all_, two, four)); print(f'  word + {lam} ({name} - word): {out(a)}   half the futures {out(h)}   a quarter {out(q)}   endless {out((8 * a - 6 * h + q) / 3)}')
    a, h, q = (value(2, 1., s, False) for s in (all_, two, four)); print(f'  played alone: {out(a)}   half {out(h)}   a quarter {out(q)}   endless {out((8 * a - 6 * h + q) / 3)}'); print('  word alone (these futures):', out(value(2, 0., all_, False)), '  a384:', out(value(2, 0., all_, True)))
if __name__ == '__main__':
    if sys.argv[1] == 'test':
        r = np.random.default_rng(int(sys.argv[2]))
        for end, see, both in ((.12, 0, 0), (0, .12, 0), (.09, .09, 0), (.09, .09, -.004)):
            L = []
            for i in range(3000):
                x = Line(); x.walk = str(i // 60); true = r.exponential(.25); e, a = r.multivariate_normal([0, 0], [[end ** 2, both], [both, see ** 2]]); x.nD, x.nS, x.nB = .6 ** 2 / 48, .5 ** 2 / 48, .62 ** 2 / 48; x.nP = x.nS + x.nB; S = true - e - a; ns = r.normal(0, x.nS ** .5)
                x.S = S + ns; x.S9 = S + r.normal(0, (x.nS / 8) ** .5); x.P = S + e + ns + r.normal(0, x.nB ** .5); x.look, x.nl, x.nBl = x.P, x.nP, x.nB; x.D = true + r.normal(0, x.nD ** .5); x.own = min(1, max(0, S)); L.append(x)
            print(f'\nmade up: end {end} seeing ahead {see}, product {both}; squares {end ** 2:.4f} {see ** 2:.4f}'); split(L, 500)
    else:
        i = sys.argv.index('--'); B = w.measured(sys.argv[1]); W = w.words(sys.argv[2:i]); E = ends(sys.argv[i + 1:]); L = lines(B, E, W)
        print(len(B), 'boards,', len(E), 'followed,', len(L), 'locks measured in full'); split(L); grade(B, E, W)
