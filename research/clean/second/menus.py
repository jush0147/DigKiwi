"""Own check of #200 from its published scores: per root, new piece and first hole, the best second-hole score when the first reply knows the hole, does not, or picks from the best k replies."""
import json, sys, numpy as np
from itertools import combinations
base = np.array([1, 2, 2, 2, 2, 2, 2, 2, 2, 1], float)
def after(h): w = base.copy(); w[h] = 0; return w / w.sum()
R = []; lost = [0, 0]
for l in open(sys.argv[1]):
    r = json.loads(l); K = len(r['q']); t = np.zeros(4); bad = [False, False]
    wx = after(r['h'])
    for q, D in r['data'].items():
        S = {}
        for b, row in D.items():
            for x, c in row: S.setdefault(x, []).append(c)
        for x, c in S.items():
            wy = after(x); M = np.array(c, float) * wy / r['n']; full = M.max(0).sum(); M = M[(M.sum(1) > 0)]; M = np.unique(M, axis=0)
            keep = [i for i in range(len(M)) if not any(j != i and (M[j] >= M[i]).all() for j in range(len(M)))]; M = M[keep]      # drop replies another one covers
            one = M.sum(1).max(); two = max([np.maximum(M[i], M[j]).sum() for i, j in combinations(range(len(M)), 2)] + [one]); three = max([np.maximum(np.maximum(M[i], M[j]), M[k]).sum() for i, j, k in combinations(range(len(M)), 3)] + [two])
            t += wx[x] / K * np.array([one, two, three, full]); bad[0] |= two < full - 1e-12; bad[1] |= three < full - 1e-12
    R.append(t); lost[0] += bad[0]; lost[1] += bad[1]
m = np.mean(R, 0) * 100; print(len(R), 'roots; later, two, three, full', m.round(5), 'recovered', ((m[1:3] - m[0]) / (m[3] - m[0])).round(4), 'roots that still lose', lost)
