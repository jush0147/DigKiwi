"""How many futures the player's own word is worth next to its own playouts (development, on the strong duels). weigh.py FILE.."""
import sys, numpy as np
STEP = [0, 1, 2, 3, 4, 6, 8, 12, 16]; X = []; locks = 0; B = []
for a, f in enumerate(sys.argv[1:]):
    last = {}
    for l in open(f):
        v = l.strip().split(',')
        if len(v) == 34: X.append([float(x) for x in v[2:]]); last[v[0]] = int(v[1]); B.append((a, v[0], int(v[1]) // 90))
    locks += sum(x - 60 for x in last.values())
X = np.array(X); n = len(X); often = n / locks * 3; unit = often * 189.41 / .528
gap, long = X[:, 0], X[:, 12:30].reshape(n, 2, 9)
print(n, 'duels; pieces per 100 rows won, by weight of the own word against 16 futures; judged by the other half, 16 more locks')
ids = {b: i for i, b in enumerate(dict.fromkeys(B))}; b = np.array([ids[x] for x in B]); w = np.random.default_rng(3).multinomial(len(ids), np.ones(len(ids)) / len(ids), 2000).astype(float); size = np.bincount(b, minlength=len(ids))
def win(j, W):
    r = 0
    for h in (0, 1): d = (W * gap + 16 * long[:, h, j]) / (W + 16); r = r + np.where(d < 0, -long[:, 1 - h, 8], 0) / 2
    s = w @ np.bincount(b, r, len(ids)) / (w @ size); return r.mean() * unit, s.std() * unit
print('weight    ', *(f'{x:>12}' for x in (0, 1, 2, 4, 8, 16, 32)))
for j in range(1, 7): print(f'{STEP[j]:2} more ', *('%6.2f+-%.2f' % win(j, W) for W in (0, 1, 2, 4, 8, 16, 32)))
# Noise of one future at each reading, and the error of the word itself.
c = np.mean(long[:, 0, 8] * long[:, 1, 8])
print('noise^2 of one future', *(f'{STEP[j]}:{((long[:, 0, j] - long[:, 1, j])**2).mean() / 4 * 32:.2f}' for j in range(9)), '| truth^2 %.3f | word error^2 %.3f' % (c, np.mean((gap - long[:, 0, 8]) * (gap - long[:, 1, 8]))))
