"""sight.py SIGHT FILES..     SIGHT: `second_sight 0:48` on boards of `boards-all`. FILES as for `room.py`. Within a lock, over its 48 futures: how the gap of a trial to V2 Wide's own lock goes
together with the gap that a small search finds which sees the whole future. 1 / (1 - r^2) is how many times as many trials the same accuracy costs without it."""
import sys, numpy as np
S = {}
for l in open(sys.argv[1]):
    s, t, *x = l.rstrip('\n').split('\t'); r = S[s, t] = {}
    for y in x: k, v = y.split('='); a, b, j = k.split(':'); r[f'{a}:{b}', int(j)] = np.array(v.split(','), float)
looks = list(dict.fromkeys(k[0] for k in next(iter(S.values())))); P = {}
for f in sys.argv[2:]:
    for l in open(f):
        s, t, c, *x = l.rstrip('\n').split('\t')
        if (s, t) not in S: continue
        r = {}
        for y in x: k, v = y.split('='); w, j = k.split(':'); r[w, int(j)] = np.array(v.split(','), float)
        for w, j in r:
            if j: P.setdefault(w, []).append((s, r[w, j] - r[w, 0], [S[s, t][k, j] - S[s, t][k, 0] for k in looks]))
for w, L in P.items():
    at = np.unique([p[0] for p in L], return_inverse=True)[1]; k = at.max() + 1; W = np.random.default_rng(1).multinomial(k, np.ones(k) / k, 4000)
    G = np.array([p[1] for p in L]); G = G - G.mean(1, keepdims=True); Z = np.array([p[2] for p in L]); Z = Z - Z.mean(2, keepdims=True)
    print(f'{w}: {len(L)} locks of {k} walks, sd of one trial {(G ** 2).sum() ** .5 / (len(L) * 47) ** .5:.3f}')
    for i, n in enumerate(looks):
        z = Z[:, i]; xy, xx, yy = (np.bincount(at, v.sum(1), k) for v in (G * z, G * G, z * z)); r = (W @ xy) / np.sqrt((W @ xx) * (W @ yy)); q = np.percentile(r, [2.5, 97.5]); m = xy.sum() / np.sqrt(xx.sum() * yy.sum())
        print(f'  sees {n:7} r {m:+.3f} [{q[0]:+.3f}, {q[1]:+.3f}], best share {xy.sum() / yy.sum():.2f}, worth {1 / (1 - m * m):.2f} times the trials')
    X = Z.transpose(0, 2, 1).reshape(-1, len(looks)); y = G.ravel(); b = np.linalg.lstsq(X, y, rcond=None)[0]; r2 = 1 - ((y - X @ b) ** 2).sum() / (y ** 2).sum(); print(f'  all of them: r^2 {r2:.3f}, worth {1 / (1 - r2):.2f} times; shares', np.round(b, 2))
