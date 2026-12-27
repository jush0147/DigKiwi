"""more_futures.py DIR OLD NEW     The cheapest follower with 108 futures a lock (36 of OLD, 72 of NEW) against its 36, graded as `slim.py`; then the player's own way of spending on the
72 new futures one by one (`Slowly::spend`), for several limits. NEW: lines of `headroom_followed` with EACH=1."""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import words as w, slow
from spend import f as tail
S = sys.argv[1].rstrip('/') + '/'; N = 's128:44:8:64:16'; B = w.measured(S + 'main.csv'); keys = list(B); at, k, R = w.weigh([b[0] for b in keys]); fold = at % 5; O, M = w.words([sys.argv[2]]), w.words([sys.argv[3]]); both = {b for b in keys if len(B[b][0]) > 1 and b in O and b in M}
E = {b: np.array([M[b][f'e{N}@{i}'] for i in range(len(B[b][0]))]) for b in both}; old = {b: O[b][f'f{N}@4'] for b in both}
def grade(T):
    def fit(use):
        P = []
        for c in range(3):
            z = np.array([(s[j], (x[j] - x[0]).mean(), T[b][j] - T[b][0]) for i in use for b in [keys[i]] if b in both for s, x in [B[b]] for j in range(1, len(s)) if slow.cls(s[j]) == c and len(x[j]) == 48 and np.isfinite(T[b][j])]); L = np.polyfit(z[:, 0], z[:, 1], 1); p = np.polyval(L, z[:, 0]); P.append((L, np.polyfit(z[:, 2] - p, z[:, 1] - p, 1)))
        return P
    P = [fit(np.flatnonzero(fold != f)) for f in range(5)]; g, n = np.zeros(len(keys)), 0
    for i, b in enumerate(keys):
        if b not in both: continue
        s, x = B[b]; v = [0.]
        for j in range(1, len(s)): L, c = P[fold[i]][slow.cls(s[j])]; p = np.polyval(L, s[j]); v.append(p + np.polyval(c, T[b][j] - T[b][0] - p) if len(x[j]) == 48 and np.isfinite(T[b][j]) else np.inf)
        j = int(np.argmin(v)); n += j > 0; g[i] = (x[0] - x[j]).mean() if j else 0.
    return g, n
say = lambda g: np.array(w.ratio(g, np.ones(len(g)), at, k, R)) * 100 / w.PACE; fmt = lambda v: f'{v[0]:+.2f}% [{v[1]:+.2f}, {v[2]:+.2f}]'
show = lambda t, g, n, base: print(f'{t:34} another lock on {100 * n / len(keys):4.1f}%, saves {fmt(say(g))}' + ('' if base is None else f', against the first {fmt(say(g - base))}'), flush=True)
print(len(both), 'boards with a choice'); base, n = grade(old); show('36 old futures', base, n, None)
for t, T in (('36 new futures', {b: E[b][:, :36].mean(1) for b in both}), ('72 new futures', {b: E[b].mean(1) for b in both}), ('108 futures', {b: (36 * old[b] + 72 * E[b].mean(1)) / 108 for b in both})): g, n = grade(T); show(t, g, n, base)
PRIOR = [[0.3011, 0.0016, 0.0070, 0.4002, -0.0017, 0.0069, 0.0101, 0.1637], [0.7064, -0.0201, 0.0181, 0.7552, -0.0352, 0.0161, 0.0209, 0.3003], [0.7421, -0.0455, 0.0206, 0.8279, -0.0751, 0.0225, 0.0298, 0.3792]]
def spend(s, X, most, cap, least, step=4):
    K = len(s); p = [PRIOR[slow.cls(v)] for v in s]; n = [0] * K; mean = [0.] + [p[i][0] * s[i] + p[i][1] for i in range(1, K)]; noise = [1.2 * q[7] for q in p]; plays = 0
    while True:
        pick = (least, 0, 0)
        for i in range(1, K):
            fresh = step + max(0, n[i] + step - n[0])
            if n[i] + step > most or plays + fresh > cap or not np.isfinite(X[i, 0]): continue
            c, v = p[i][5], p[i][6]; told = lambda m: c * c / (v + noise[i] / m) if m else 0.; d = max(told(n[i] + step) - told(n[i]), 1e-12) ** .5; u = d * tail(abs(mean[i] - min(mean[:i] + mean[i + 1:])) / d) / fresh
            if u > pick[0]: pick = (u, i, fresh)
        _, i, fresh = pick
        if i == 0: return int(np.argmin(mean)), plays
        n[i] += step; n[0] = max(n[0], n[i]); plays += fresh; d = X[i, :n[i]] - X[0, :n[i]]; m = d.mean(); a, o, _, a4, o4, c, v, one = p[i]; noise[i] = (6 * one + ((d - m) ** 2).sum()) / (5 + n[i]); mean[i] = a * s[i] + o + c / (v + noise[i] / n[i]) * (m - a4 * s[i] - o4)
for most, cap, least in ((36, 80, 1e-6), (36, 80, 0.), (36, 999, 0.), (72, 80, 0.), (72, 150, 1e-6), (72, 150, 0.), (72, 999, 0.)):
    g, c, u = np.zeros(len(keys)), 0, 0
    for i, b in enumerate(keys):
        if b in both: j, z = spend(B[b][0], E[b], most, cap, least); u += z; c += j > 0; x = B[b][1]; g[i] = (x[0][:len(x[j])] - x[j]).mean() if j else 0.
    show(f'spent: {most} futures, {cap} plays, {least:g}', g, c, base); print(f'      {u / len(keys):.1f} plays a board')
