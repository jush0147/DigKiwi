"""hidden.py MEASURED BOARDS WORDS [COLUMN] [-- ENDS..]   Does V2 Wide's word overrate digging at once, in proportion to the garbage rows it cannot see yet?
A lock against the player's own, measured in all shared futures: D the real gap in rows, S the gap in the word (COLUMN, default a192), and
X = (digs - own digs) x hidden, hidden = 8 - garbage rows in sight before the lock, at least 0. Least squares D = b S + beta X; intervals over walks.
With ENDS.. after `--` also where beta sits: D - P (seeing ahead) and P - S (the price of the end) on the same S and X, see ends.py.
MEASURED: lines of `headroom` or `headroom_check`; BOARDS: lines of `headroom_boards` or `headroom_check_boards`; WORDS: lines of `headroom_words`."""
import sys, os, json, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import words as w
def measured(path):
    B = {}
    for l in open(path):
        head, *rest = l.rstrip('\n').split('|')[0].split(';'); s, t = head.split(',')[:2]; x = [list(map(float, r.split(','))) for r in rest]
        B[s, int(t)] = [r[0] for r in x], [np.array(r[1:]) / 1000 for r in x]
    return B
def pairs(B, boards, W, col):
    P = []
    for l in open(boards):
        s, t, v, o = l.rstrip('\n').split('\t'); k = s, int(t); g = json.loads(o)['garbage_rows']; dig = [int(x.split(',')[2]) for x in v.split(';')]
        if k not in W or k not in B or len(dig) < 2: continue
        said, c = B[k]; assert len(said) == len(dig); a = W[k][col]
        for j in range(1, len(dig)):
            if len(c[j]) == len(c[0]) > 12: P.append((k[0], g, dig[j] - dig[0], said[j], a[j] - a[0], (c[j] - c[0]).mean()))
    return P
def where(measured_, boards, words_, paths, col):
    import ends as en
    B = w.measured(measured_); W = w.words([words_]); E = en.ends(paths); P = []
    for l in open(boards):
        s, t, v, o = l.rstrip('\n').split('\t'); k = s, int(t); g = json.loads(o)['garbage_rows']; dig = [int(x.split(',')[2]) for x in v.split(';')]
        if k not in E or k not in B: continue
        X = E[k]; ok = np.isfinite(X[:, :, 0]).all(0); said, c = B[k]
        if ok.sum() < 24: continue
        for j in range(1, len(dig)):
            if len(c[j]) == len(c[0]) > 12: S, look, played = (X[j] - X[0])[ok].mean(0); D = (c[j] - c[0]).mean(); P.append((k[0], W[k][col][j] - W[k][col][0], (dig[j] - dig[0]) * max(0, 8 - g), D - played, played - S, D - S))
    S, X, ahead, end, both = np.array([p[1:] for p in P], float).T; u, at = np.unique([p[0] for p in P], return_inverse=True); r = np.random.default_rng(1); R = np.array([np.bincount(r.integers(0, len(u), len(u)), minlength=len(u)) for _ in range(4000)])
    def beta(y):
        T = [(x.sum(), R @ x) for x in (np.bincount(at, a * b, len(u)) for a, b in ((S, S), (S, X), (X, X), (S, y), (X, y)))]; return [(T[0][i] * T[4][i] - T[1][i] * T[3][i]) / (T[0][i] * T[2][i] - T[1][i] ** 2) for i in (0, 1)]
    print(f'Where beta sits: {len(u)} walks, {len(P)} locks')
    for name, y in (('all of it, D - S', both), ('seeing ahead, D - P', ahead), ('the end, P - S', end), ('seeing ahead less the end', ahead - end)): b = beta(y); print(f'  {name:26} %+.4f [%+.4f, %+.4f]' % (b[0], *np.percentile(b[1], [2.5, 97.5])))
if __name__ == '__main__':
    tail = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []; sys.argv = sys.argv[:sys.argv.index('--')] if tail else sys.argv
    B = measured(sys.argv[1]); W = w.words([sys.argv[3]]); col = sys.argv[4] if len(sys.argv) > 4 else 'a192'; P = pairs(B, sys.argv[2], W, col); g, dig, said, S, D = np.array([p[1:] for p in P], float).T
    X = dig * np.maximum(0, 8 - g); u, at = np.unique([p[0] for p in P], return_inverse=True); r = np.random.default_rng(1); R = np.array([np.bincount(r.integers(0, len(u), len(u)), minlength=len(u)) for _ in range(4000)])
    def fit(m):
        s = [np.bincount(at[m], (a * b)[m], len(u)) for a, b in ((S, S), (S, X), (X, X), (S, D), (X, D))]; T = [(x.sum(), R @ x) for x in s]
        f = lambda i: ((T[2][i] * T[3][i] - T[1][i] * T[4][i]) / (T[0][i] * T[2][i] - T[1][i] ** 2), (T[0][i] * T[4][i] - T[1][i] * T[3][i]) / (T[0][i] * T[2][i] - T[1][i] ** 2)); return f(0), f(1)
    show = lambda x, y: '%+.4f [%+.4f, %+.4f]' % (x, *np.percentile(y, [2.5, 97.5]))
    print(f'{len(u)} walks, {len(P)} locks measured in all futures; word {col}')
    for name, m in (('all', g > -1), ('word within 0.5', said < .5)): a, b = fit(m); print(f'  {name:16} b {show(a[0], b[0])}   beta {show(a[1], b[1])} rows per hidden row   ({m.sum()} locks, {int((X[m] != 0).sum())} with X)')
    b0 = fit(g > -1)[0][0]; e = D - b0 * S; print('  remainder D - b S by rows in sight: digs where the own lock does not / the other way / same')
    for i in np.unique(g): print(f'   {int(i)}:  ' + '   '.join(f'{e[q].mean():+.3f} +- {e[q].std() / q.sum() ** .5:.3f} ({q.sum()})' if (q := (g == i) & (dig == s)).sum() > 5 else '-' for s in (1, -1, 0)))
    if tail: where(sys.argv[1], sys.argv[2], sys.argv[3], tail, col)
