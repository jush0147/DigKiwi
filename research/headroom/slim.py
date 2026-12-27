"""slim.py DIR FILE [LOCKS]    Cheaper players who play on, graded as `fair.py` grades every teacher: FILE holds lines of `headroom_followed`. Each against `w1` of DIR/followed.tsv on the same boards."""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import words as w, slow
S = sys.argv[1].rstrip('/') + '/'; d = sys.argv[3] if len(sys.argv) > 3 else '4'; B = w.measured(S + 'main.csv'); keys = list(B); at, k, R = w.weigh([b[0] for b in keys]); fold = at % 5; A, F = w.words([S + 'followed.tsv']), w.words([sys.argv[2]])
def grade(T, name, both):
    def fit(use):
        P = []
        for c in range(3):
            z = np.array([(s[j], (x[j] - x[0]).mean(), T[b][f'f{name}@{d}'][j] - T[b][f'f{name}@{d}'][0]) for i in use for b in [keys[i]] if b in both for s, x in [B[b]] for j in range(1, len(s)) if slow.cls(s[j]) == c and len(x[j]) == 48 and np.isfinite(T[b][f'f{name}@{d}'][j])]); L = np.polyfit(z[:, 0], z[:, 1], 1); p = np.polyval(L, z[:, 0]); P.append((L, np.polyfit(z[:, 2] - p, z[:, 1] - p, 1)))
        return P
    P = [fit(np.flatnonzero(fold != f)) for f in range(5)]; g, n, sd = np.zeros(len(keys)), 0, []
    for i, b in enumerate(keys):
        if b not in both: continue
        s, x = B[b]; f = T[b][f'f{name}@{d}']; v = [0.]; sd += [float(y) for y in T[b][f's{name}@{d}'][1:] if np.isfinite(y)]
        for j in range(1, len(s)): L, c = P[fold[i]][slow.cls(s[j])]; p = np.polyval(L, s[j]); v.append(p + np.polyval(c, f[j] - f[0] - p) if len(x[j]) == 48 and np.isfinite(f[j]) else np.inf)
        j = int(np.argmin(v)); n += j > 0; g[i] = (x[0] - x[j]).mean() if j else 0.
    return g, n, np.sqrt(np.mean(np.square(sd)))
names = [x[1:].split('@')[0] for x in next(iter(F.values())) if x[0] == 'f' and x.endswith('@' + d)]; both = {b for b in keys if b in A and b in F and len(B[b][0]) > 1}; have = np.array([len(B[b][0]) < 2 or b in both for b in keys]); say = lambda g: np.array(w.ratio(np.where(have, g, 0.), have.astype(float), at, k, R)) * 100 / w.PACE
print(f'{len(both)} boards with a choice judged by all, {d} locks played on'); base = grade(A, 'w1', both)
for name, (g, n, sd) in [('w1', base)] + [(x, grade(F, x, both)) for x in names]: v, u = say(g), say(g - base[0]); print(f'{name:18} another lock on {100 * n / have.sum():4.1f}%, saves {v[0]:+.2f}% [{v[1]:+.2f}, {v[2]:+.2f}], against w1 {u[0]:+.2f}% [{u[1]:+.2f}, {u[2]:+.2f}], one future off by {sd:.3f} rows')
