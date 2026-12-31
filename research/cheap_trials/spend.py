"""spend.py DIR MS TABLE..   What ways of spending plays save on the exam of #212. DIR has main.csv (the priced exam) and words.py; TABLE: lines of `cheap_table` (futures of several
files are put together); MS: one play on one thread. The numbers of the rule are fitted on four fifths of the walks and graded on the last fifth. One line a rule."""
import sys, os, math, numpy as np
D = sys.argv[1].rstrip('/'); sys.path[:0] = [D, os.environ.get('WORDS', D)]; import words as w
B = w.measured(D + '/main.csv'); ms = float(sys.argv[2]); T = {}
for p in sys.argv[3:]:
    for l in open(p):
        s, t, *r = l.rstrip('\n').split('\t'); x = np.array([v.split(',') for v in r], float); k = (s, int(t)); T[k] = np.hstack([T[k], x]) if k in T else x
keys = [b for b in B if len(B[b][0]) < 2 or b in T]; at, K, R = w.weigh([b[0] for b in keys]); fold = at % 5; cls = lambda s: (s >= .1) + (s >= .4)
def fit(use):
    P = []
    for c in range(3):
        z = []
        for i in use:
            b = keys[i]; s, x = B[b]
            for j in range(1, len(s)):
                if cls(s[j]) == c and len(x[j]) == 48: d = T[b][j] - T[b][0]; z.append((s[j], (x[j] - x[0]).mean(), (x[j] - x[0]).var(ddof=1) / 48, d.mean(), d.var(ddof=1), len(d)))
        z = np.array(z); z = z[np.abs(z[:, 3]) < 5]; L, M = np.polyfit(z[:, 0], z[:, 1], 1), np.polyfit(z[:, 0], z[:, 3], 1); r, q = z[:, 1] - np.polyval(L, z[:, 0]), z[:, 3] - np.polyval(M, z[:, 0]); one = z[:, 4].mean()
        P.append([*L, max((r ** 2 - z[:, 2]).mean(), 1e-4), *M, (r * q).mean(), max((q ** 2 - z[:, 4] / z[:, 5]).mean(), 1e-3), one])
    return P
def worth(z): return max(math.exp(-z * z / 2) / 2.5066282746 - z * .5 * math.erfc(z / 2 ** .5), 0.)
def spend(s, X, P, most, cap, least, step=4, fan=6, gap=1.):
    K = len(s); p = [P[cls(v)] for v in s]; n = [0] * K; mean = [0.] + [p[i][0] * s[i] + p[i][1] for i in range(1, K)]; noise = [1.2 * q[7] for q in p]; plays = 0
    while True:
        pick = (least, 0, 0)
        for i in range(1, min(K, fan)):
            fresh = step + max(0, n[i] + step - n[0])
            if n[i] + step > most or plays + fresh > cap or s[i] > gap: continue
            c, v = p[i][5], p[i][6]; told = lambda m: c * c / (v + noise[i] / m) if m else 0.; d = max(told(n[i] + step) - told(n[i]), 1e-12) ** .5; u = d * worth(abs(mean[i] - min(mean[:i] + mean[i + 1:])) / d) / fresh
            if u > pick[0]: pick = (u, i, fresh)
        _, i, fresh = pick
        if i == 0: return min(range(K), key=lambda j: mean[j]), plays
        n[i] += step; n[0] = max(n[0], n[i]); plays += fresh; d = X[i, :n[i]] - X[0, :n[i]]; m = d.mean(); a, o, _, a4, o4, c, v, one = p[i]
        noise[i] = (6 * one + ((d - m) ** 2).sum()) / (5 + n[i]); mean[i] = a * s[i] + o + c / (v + noise[i] / n[i]) * (m - a4 * s[i] - o4)
say = lambda g: np.array(w.ratio(g, np.ones(len(g)), at, K, R)) * 100 / w.PACE; fmt = lambda v: f'{v[0]:+.2f}% [{v[1]:+.2f}, {v[2]:+.2f}]'
def run(P, rule):
    g, c, u = np.zeros(len(keys)), 0, []
    for i, b in enumerate(keys):
        if len(B[b][0]) < 2: u.append(0); continue
        s, x = B[b]; j, z = spend(s, T[b], P[fold[i]], *rule); u.append(z); c += j > 0
        if j: m = min(len(x[0]), len(x[j])); g[i] = (x[0][:m] - x[j][:m]).mean()
    return g, c / len(keys), np.array(u)
if __name__ == '__main__':
    P = [fit(np.flatnonzero(fold != f)) for f in range(5)]; print(len(keys), 'boards,', next(iter(T.values())).shape[1], 'futures; the numbers from all walks:'); [print('    [' + ', '.join(f'{v:.4f}' for v in x) + '],') for x in fit(range(len(keys)))]
    M = next(iter(T.values())).shape[1]; rules = [(36, 80, 1e-6), (36, 80, 1e-7), (36, 150, 1e-7), (M, 80, 1e-6), (M, 80, 1e-7), (M, 120, 1e-7), (M, 150, 1e-7), (M, 150, 1e-8), (M, 9999, 0.), (M, 40, 1e-6), (M, 60, 1e-7)] if not os.environ.get('RULES') else eval(os.environ['RULES'])
    for r in rules: g, c, u = run(P, r); print(f'{str(r):28} other lock {100 * c:4.1f}%, plays {u.mean():5.1f} a board, 95% {np.percentile(u, 95):.0f}, most {u.max()}, on four cores {u.mean() * ms / 4:4.0f} ms, most {u.max() * ms / 4:4.0f}; saves {fmt(say(g))}', flush=True)
