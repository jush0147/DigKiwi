"""Looked at after result.txt: how the size at the stop scales with the gap, piece luck alone, an early cap, fewer looks.
python3 after.py LEAF_DIR"""
import sys; D = sys.argv[1]; sys.argv = ['run.py', D, '0', '0']
import contextlib, io, numpy as np
src = open(__file__.replace('after.py', 'run.py')).read(); exec(src[:src.index('rng = ')])
rng = np.random.default_rng(7); print('pair                    gap/sd  median  90%  median*(gap/sd)^2 | piece luck only: gap median never | looks every 50: median | false alarms, piece only')
for b, a in itertools.combinations(NAMES, 2):
    P = {k: z[k] * [1, 0] for k in NAMES}; full = live(y[a], y[b], z[a], z[b]); fp = live(y[a], y[b], P[a], P[b]); A, B, C = [], [], []
    coarse = np.where(T % 50 == 0, RAD[300], 1e9)
    for _ in range(400):
        p = rng.permutation(N); v = live(y[a][p], y[b][p], z[a][p], z[b][p]); A.append(stop(*v, RAD[300])[0]); C.append(stop(*v, coarse)[0])
        B.append(stop(*live(y[a][p], y[b][p], P[a][p], P[b][p]), RAD[300])[0])
    q = lambda v, f: np.sort(np.where(np.array(v) > 0, v, np.inf))[int(f * len(v))]
    null = 0
    for _ in range(1000):
        p = rng.integers(N, size=N); null += stop(*live(y[a][p] - fp[0][-1], y[b][p], P[a][p], P[b][p]), RAD[300])[0] > 0
    r = abs(full[0][-1] / full[1][-1]); print(f'{a + " - " + b:22s} {r:6.3f} {q(A, .5):7.0f} {q(A, .9):5.0f} {q(A, .5) * r * r:8.1f} {q(A, .9) * r * r:8.1f} | {fp[0][-1]:+.3f} {q(B, .5):6.0f} {np.mean(np.array(B) == 0):5.1%} | {q(C, .5):5.0f} | {null / 1000:.1%}', flush=True)
