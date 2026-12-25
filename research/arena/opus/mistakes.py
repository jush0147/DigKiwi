"""mistakes.py LEARN.csv LEARN-boards.csv [TEST.csv TEST-boards.csv]   Do the network's mistakes follow a rule? Without TEST, ten-fold by decision.
Learns, from pairs of boards of one decision, a small correction (ridge) from things that can be counted, and measures the squared error of
network + correction on decisions that it has not seen. The futures' noise is taken out as in errors.py: with p1 and p2 from separate halves."""
import sys, itertools, numpy as np
NAMES = ['network', 'opus_d', 'opus_e', 'opus_words', 'plain']; rng = np.random.default_rng(5); SAVE = sys.argv.pop(sys.argv.index('--save') + 1) if '--save' in sys.argv else None; sys.argv = [x for x in sys.argv if x != '--save']
def words(b):
    lo, hi, hold, bag, *c = [int(float(x)) for x in b]; cap = lo | hi << 30; r = [cap >> 10 * y & 1023 for y in range(6)]; n = lambda x: bin(x).count('1')
    h = [max([y + 1 for y in range(6) if r[y] >> x & 1], default=0) for x in range(10)]; roof = [0] * 7
    for y in range(5, -1, -1): roof[y] = roof[y + 1] | r[y]
    cave = [~r[y] & 1023 & roof[y + 1] for y in range(6)]; left = [(x << 1 | 1) & 1023 for x in r]; right = [x >> 1 | 512 for x in r]
    work = [sum(10 - n(r[y]) for y in range(6) if r[y] >> x & 1) if x < 10 else 0 for x in c]; over = [h[x] if x < 10 else 0 for x in c]
    below = lambda y: sum(1 for x in range(10) if r[y] >> x & 1 and any(cave[z] >> x & 1 for z in range(y)))
    w = dict(cells=n(cap), covered=sum(map(n, cave)), broken_rows=sum(x != 0 for x in cave), load=sum(below(y) for y in range(6)), slots=sum(n(~r[y] & left[y] & right[y] & 1023) for y in range(6)),
             openings=sum(n(~r[y] & (left[y] ^ right[y]) & 1023) for y in range(4)) / 2, tallest=max(h), tall3=max(max(h) - 3, 0), steps=sum(abs(h[i] - h[i + 1]) for i in range(9)), high=max(over[:2]))
    for i in range(4): w[f'work{i}'] = work[i]; w[f'over{i}'] = over[i]; w[f'lid{i}'] = float(over[i] > 0)
    for y in range(3): w[f'row{y}'] = n(r[y]); w[f'full{y}'] = float(n(r[y]) >= 8)
    for p, q in enumerate('IOTSZJL'): w['hold ' + q] = float(hold == p); w['hold %s lid' % q] = float(hold == p and over[0] > 0)
    w['two lids'] = float(over[0] > 0 and over[1] > 0); w['no lids'] = float(over[0] == 0 and over[1] == 0); w['work01'] = work[0] * work[1] / 10; w['wide'] = float(n(r[0]) <= 3)
    return w
def read(f, g):
    B, one = {}, set()  # one: one piece left in the bag, see errors.py
    for l in open(g):
        v = l.split(','); w = words(v[2:10])
        if bin(int(float(v[5]))).count('1') == 1: one.add((v[0], v[1]))
        if len(v) > 12: assert np.allclose(list(w.values()), [float(x) for x in v[12:]]), (l, w)  # what the player counts
        B.setdefault((v[0], v[1]), []).append(w)
    G = {}
    for l in open(f):
        v = l.split(',')
        if len(v) == 9: G.setdefault((v[0], v[1]), []).append([float(x) for x in v[2:]])
    k = [x for x in G if len(G[x]) == 4 and x not in one]; names = list(B[k[0]][0]); return np.array([G[x] for x in k]), np.array([[[w[n] for n in names] for w in B[x]] for x in k], float), names
P = list(itertools.combinations(range(4), 2)); pair = lambda A: np.stack([A[:, i] - A[:, j] for i, j in P], 1)
Y, W, names = read(*sys.argv[1:3]); names = NAMES + names; X = np.concatenate([Y[:, :, :5], W], 2)
def learn(X, Y, use, l2=30.):
    x, y = pair(X[:, :, use]).reshape(-1, len(use)), pair(((Y[:, :, 5] + Y[:, :, 6]) / 2 - Y[:, :, 0])[..., None]).reshape(-1); s = x.std(0) + 1e-9; x = x / s
    return np.linalg.solve(x.T @ x + l2 * np.eye(len(use)), x.T @ y) / s
def errors(X, Y, use, b):
    d = pair((Y[:, :, 0] + X[:, :, use] @ b)[..., None])[..., 0]; p = pair(Y[:, :, 5:]); return ((d - p[..., 0]) * (d - p[..., 1])).mean(1) / 2
def show(name, e):
    m = e[rng.integers(0, len(e), (2000, len(e)))].mean(1); print(f'{name:46} squared error {e.mean():.4f} [{np.percentile(m, 2.5):.4f}, {np.percentile(m, 97.5):.4f}], {max(e.mean(), 0) ** .5:.3f} rows', flush=True)
CHOICES = {'the network': [], 'the network, stretched': [0], 'with the formulas': list(range(5)), 'with things to count': [0] + list(range(5, len(names))), 'with both': list(range(len(names)))}
print(len(Y), 'decisions to learn from')
if len(sys.argv) > 3: TY, TW, _ = read(*sys.argv[3:5]); TX = np.concatenate([TY[:, :, :5], TW], 2); print(len(TY), 'other decisions to test on')
for name, use in CHOICES.items():
    if len(sys.argv) > 3: e = errors(TX, TY, use, learn(X, Y, use) if use else np.zeros(0))
    else:
        fold = np.arange(len(Y)) % 10; e = np.zeros(len(Y))
        for k in range(10): e[fold == k] = errors(X[fold == k], Y[fold == k], use, learn(X[fold != k], Y[fold != k], use) if use else np.zeros(0))
    show(name, e)
use = CHOICES['with things to count']; b = learn(X, Y, use); s = pair(X[:, :, use]).reshape(-1, len(use)).std(0); print('largest parts of the correction, in rows for a usual difference: ' + ', '.join(f'{names[use[i]]} {b[i] * s[i]:+.3f}' for i in np.argsort(-abs(b * s))[:14]))
if SAVE: open(SAVE, 'w').write(' '.join(f'{x:.6f}' for x in b))
