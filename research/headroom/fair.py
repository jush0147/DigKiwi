"""fair.py DIR   The same question asked of every teacher in the same two ways: take the lock with the best mean as it is (plain), or weigh that mean against
what V2 Wide says and how such words usually turn out (with the word, as `headroom.py` does for its floor). Priced only on futures the teacher never used."""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import words as w
S = sys.argv[1].rstrip('/') + '/'; B = w.measured(S + 'main.csv'); keys = list(B); at, k, R = w.weigh([b[0] for b in keys]); CUT = (.1, .4); cls = lambda s: int(np.searchsorted(CUT, s, 'right')); fold = at % 5
def fit(T, use):
    """How the true gap (from futures of the grader) goes with the word, by class: a line and the spread around it, and the error of the teacher's mean gap."""
    P = []
    for c in range(3):
        W, G, N, E, V = [], [], [], [], []
        for i in use:
            s, x = B[keys[i]]
            if keys[i] not in T: continue
            t, e = T[keys[i]]
            for j in range(1, len(s)):
                if cls(s[j]) == c and np.isfinite(t[j]) and len(x[j]) == 48: d = x[j] - x[0]; W.append(s[j]); G.append(d.mean()); N.append(d.var(ddof=1) / 48); E.append(t[j] - t[0]); V.append(e[j] ** 2)
        W, G, N, E, V = map(np.array, (W, G, N, E, V)); L = np.polyfit(W, G, 1); r = G - np.polyval(L, W); z = E - np.polyval(L, W); t2 = max((r ** 2 - N).mean(), 1e-5); cov = (r * z).mean() if len(r) else 0     # teacher and grader never share futures here
        b = np.polyfit(z, r, 1); P.append((L, b))
    return P
def grade(T, name, grader=None):
    g, h, n, m = np.zeros(len(keys)), np.zeros(len(keys)), 0, 0; P = [fit(T, np.flatnonzero(fold != f)) for f in range(5)]
    for i, b in enumerate(keys):
        s, x = B[b]
        if len(s) < 2 or b not in T: continue
        t, e = T[b]; q = np.where(np.isfinite(t), t - t[0], np.inf); a = int(np.argmin(q)); v = [0.]
        for j in range(1, len(s)):
            if not np.isfinite(q[j]) or len(x[j]) < 48: v.append(np.inf); continue
            L, c = P[fold[i]][cls(s[j])]; p = np.polyval(L, s[j]); v.append(p + np.polyval(c, q[j] - p))
        d = int(np.argmin(v)); f = lambda j: (x[0][:len(x[j])] - x[j]).mean() if j else 0.
        g[i], h[i] = f(a), f(d); n += a > 0; m += d > 0
    for z, y, u in (('plain', g, n), ('with the word', h, m)): v = np.array(w.ratio(y, np.ones(len(y)), at, k, R)) * 100 / w.PACE; print(f'{name:42} {z:14} another lock {100 * u / len(keys):4.1f}%, saves {v[0]:+.2f}% [{v[1]:+.2f}, {v[2]:+.2f}]')
def load(f, key, spread): return {b: (x[key], np.nan_to_num(x[spread]) if spread in x else np.zeros(len(x[key]))) for b, x in w.words([S + f]).items()}
F = w.words([S + 'followed.tsv'])
for d in (2, 3, 4): grade({b: (x[f'fw1@{d}'], x[f'sw1@{d}'] / 6) for b, x in F.items()}, f'V2 Wide of 12, 36 futures, {d} locks')
for f, name in (('one.tsv', 'width 16, 48 futures, 8 locks'), ('four.tsv', 'four ways, luck paid for, 24 futures, 8 locks')):
    x = w.words([S + f]); q = [z for z in next(iter(x.values())) if z.endswith('@8')][0]; grade({b: (y[q], np.zeros(len(y[q]))) for b, y in x.items()}, name)
def halves(first, reps=8):
    """The benchmark's own futures of eight locks: a teacher on 36 of them, priced on the other 12, over the four quarters."""
    r = {}
    for name in ('plain', 'with the word'): r[name] = [np.zeros(len(keys)), 0]
    for quarter in range(4):
        out = np.arange(48) % 4 == quarter; X = {b: (s, [y[out] if len(y) == 48 else None for y in x]) for b, (s, x) in B.items()}; T = {b: np.array([y[~out].mean() if len(y) == 48 else np.nan for y in x]) for b, (s, x) in B.items() if len(s) > 1}
        for f in range(5):
            P = []
            for c in range(3):
                z = np.array([(s[j], T[b][j] - T[b][0], (X[b][1][j] - X[b][1][0]).mean()) for i, b in enumerate(keys) if fold[i] != f and b in T for s in [B[b][0]] for j in range(1, len(s)) if cls(s[j]) == c and np.isfinite(T[b][j])]); L = np.polyfit(z[:, 0], z[:, 2], 1); p = np.polyval(L, z[:, 0]); P.append((L, np.polyfit(z[:, 1] - p, z[:, 2] - p, 1)))
            for i in np.flatnonzero(fold == f):
                b = keys[i]
                if b not in T: continue
                s = B[b][0]; q = T[b] - T[b][0]; a = int(np.nanargmin(q)); v = [0.] + [np.inf if not np.isfinite(q[j]) else np.polyval(P[cls(s[j])][0], s[j]) + np.polyval(P[cls(s[j])][1], q[j] - np.polyval(P[cls(s[j])][0], s[j])) for j in range(1, len(s))]
                for name, d in (('plain', a), ('with the word', int(np.argmin(v)))):
                    if d: r[name][0][i] += (X[b][1][0] - X[b][1][d]).mean() / 4; r[name][1] += .25
    for name, (y, u) in r.items(): v = np.array(w.ratio(y, np.ones(len(y)), at, k, R)) * 100 / w.PACE; print(f'{"V2 Wide of 12, 36 futures, 8 locks":42} {name:14} another lock {100 * u / len(keys):4.1f}%, saves {v[0]:+.2f}% [{v[1]:+.2f}, {v[2]:+.2f}]')
halves(36)
