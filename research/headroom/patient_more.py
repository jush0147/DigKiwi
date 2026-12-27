"""How much more trying is worth if the normal model behind `Slowly` is right: true gaps, four-lock gaps and noise drawn from its numbers, choice by the same rule of spending. Model only."""
import sys, os, numpy as np                                                          # DIR
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import words as w, slow
P = {'s128': [[0.3011, 0.0016, 0.0070, 0.4002, -0.0017, 0.0069, 0.0101, 0.1637], [0.7064, -0.0201, 0.0181, 0.7552, -0.0352, 0.0161, 0.0209, 0.3003], [0.7421, -0.0455, 0.0206, 0.8279, -0.0751, 0.0225, 0.0298, 0.3792]], 'w1': [[0.3013, 0.0016, 0.0070, 0.3881, 0.0048, 0.0072, 0.0085, 0.1388], [0.7060, -0.0200, 0.0181, 0.7863, -0.0418, 0.0166, 0.0188, 0.2524], [0.7421, -0.0455, 0.0206, 0.8343, -0.0727, 0.0233, 0.0287, 0.3205]]}
B = w.measured(sys.argv[1].rstrip('/') + '/main.csv'); S = [np.array(b[0]) for b in B.values()]; r = np.random.default_rng(1)
for n, p in P.items():
    p = np.array(p); out = []
    for f in (12, 24, 36, 72, 108, 144, 1e9):
        g = 0
        for s in S:
            if len(s) < 2: continue
            c = np.array([slow.cls(v) for v in s[1:]]); a, o, t, _, _, C, V, N = p[c].T; line = a * s[1:] + o; e = np.sqrt(C * C / (V + N / f)); m = line + e * r.standard_normal((400, len(e))); g += np.maximum(-m.min(1), 0).mean()
        out.append(f'{f:.0f}: {100 * g / len(S) / w.PACE:+.2f}%')
    print(n, 'all locks tried in so many futures:', ', '.join(out))
