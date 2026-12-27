"""slow4.py DIR   The numbers of `slow.py` for a player who tries four locks out instead of eight, from the runs of `headroom_followed`: by class of V2 Wide's word, the line of the
true gap (slope, offset), its spread, the line of the four-lock gap, how the two go together, the spread of the four-lock gap, and the noise of one future."""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import words as w, slow
S = sys.argv[1].rstrip('/') + '/'; B = w.measured(S + 'main.csv'); F = w.words([S + 'followed.tsv']); keys = list(B); at, k, R = w.weigh([b[0] for b in keys], 4000); fold = at % 5
def fit(use):
    P = []
    for c in range(3):
        z = np.array([(s[j], (x[j] - x[0]).mean(), (x[j] - x[0]).var(ddof=1) / 48, F[b]['fw1@4'][j] - F[b]['fw1@4'][0], F[b]['sw1@4'][j] ** 2) for i in use for b in [keys[i]] if b in F for s, x in [B[b]] for j in range(1, len(s)) if slow.cls(s[j]) == c and len(x[j]) == 48 and np.isfinite(F[b]['fw1@4'][j])])
        L, M = np.polyfit(z[:, 0], z[:, 1], 1), np.polyfit(z[:, 0], z[:, 3], 1); r, q = z[:, 1] - np.polyval(L, z[:, 0]), z[:, 3] - np.polyval(M, z[:, 0]); one = z[:, 4].mean() * 36 / 35
        P.append([*L, max((r ** 2 - z[:, 2]).mean(), 1e-4), *M, (r * q).mean(), max((q ** 2).mean() - one / 36, 1e-4), one])
    return P
if __name__ == '__main__':
    [print(' '.join(f'{v:.4f}' for v in x)) for x in fit(np.arange(len(keys)))]; Q = [fit(np.flatnonzero(fold != f)) for f in range(5)]; g, c = np.zeros(len(keys)), 0
    for i, b in enumerate(keys):
        s, x = B[b]
        if len(s) < 2 or b not in F: continue
        m = [0.]
        for j in range(1, len(s)):
            a, o, t, a4, o4, C, V, N = Q[fold[i]][slow.cls(s[j])]; d = F[b]['fw1@4'][j] - F[b]['fw1@4'][0]; m.append(a * s[j] + o + C / (V + N / 36) * (d - a4 * s[j] - o4) if np.isfinite(d) and len(x[j]) == 48 else 99.)
        j = int(np.argmin(m)); c += j > 0
        if j: g[i] = (x[0] - x[j]).mean()
    v = np.array(w.ratio(g, np.ones(len(g)), at, k, R)) * 100 / w.PACE; print(f'four locks, 36 futures, all played: saves {v[0]:+.2f}% [{v[1]:+.2f}, {v[2]:+.2f}], another lock on {c / len(keys) * 100:.1f}%')
