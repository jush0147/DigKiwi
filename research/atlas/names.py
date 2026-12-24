"""names.py FILE BOARDS CAPS  How much of `atlas futures` do features with a plain meaning rebuild?
Every future weighs the features in its own way: weights from one half of the boards, tested on the other half."""
import sys, numpy as np
B = int(sys.argv[2]); x = np.fromfile(sys.argv[1], '<f4').reshape(-1, B, 8).transpose(1, 0, 2).astype(float)
n = open(sys.argv[3], 'rb').read(); N = len(n) // 12; caps = np.frombuffer(n, '<u8', N)[:B]; w = np.frombuffer(n, '<u4', N, 8 * N)[:B].astype(float)
cell = np.array([[(int(c) >> i) & 1 for i in range(60)] for c in caps]).reshape(B, 6, 10)
high = np.array([[max([r + 1 for r in range(6) if b[r, k]], default=0) for k in range(10)] for b in cell])
covered = np.array([[sum(1 for r in range(high[i, k]) if not cell[i, r, k]) for k in range(10)] for i in range(B)])
step = np.diff(high, axis=1)
hot = lambda a, vals: np.concatenate([(a == v) for v in vals], 1).astype(float)
# Bottom shapes of every piece as height steps between its columns: a spot fits when the ground has the same steps.
SHAPES = {'I': [(0, 0, 0), ()], 'O': [(0,)], 'T': [(0, 0), (-1, 1), (1,), (-1,)], 'S': [(0, 1), (-1,)], 'Z': [(-1, 0), (1,)], 'J': [(0, 0), (0, -1), (0,), (2,)], 'L': [(0, 0), (1, 0), (0,), (-2,)]}
def spots(f):
    k = len(f)
    return np.stack([np.all(step[:, i:i + k] == f, 1) if k else np.ones(B, bool) for i in range(10 - k)], 1)
fits = {p: np.concatenate([spots(f) for f in fs if f], 1) for p, fs in SHAPES.items()}
count = np.stack([v.sum(1) for v in fits.values()], 1).astype(float)
any_ = (count > 0).astype(float)
gaps = np.stack([10 - cell[:, r].sum(1) for r in range(6)], 1).astype(float)
low = high == high.min(1, keepdims=True)
sets = {
    'cells, height, covered (3)': np.stack([cell.sum((1, 2)), high.max(1), covered.sum(1)], 1),
    'and does each piece fit somewhere (10)': np.concatenate([np.stack([cell.sum((1, 2)), high.max(1), covered.sum(1)], 1), any_], 1),
    'and how many spots each piece has (17)': np.concatenate([np.stack([cell.sum((1, 2)), high.max(1), covered.sum(1)], 1), any_, count], 1),
    'ten heights and covered (11)': np.concatenate([high, covered.sum(1, keepdims=True)], 1),
    'the 60 cells': cell.reshape(B, 60),
    'heights step by step (63) and covered (10), heights (10)': np.concatenate([hot(step, range(-3, 4)), covered, high], 1),
    'all of these': np.concatenate([cell.reshape(B, 60), hot(step, range(-3, 4)), covered, high, any_, count, gaps], 1),
}
x -= (x * w[:, None, None]).sum(0) / w.sum(); half = x.shape[1] // 2
a, b = x[:, :half].reshape(B, -1), x[:, half:].reshape(B, -1); r = np.sqrt(w)[:, None]
u = np.linalg.svd(a * r, full_matrices=False)[0] / r
for k in (3, 10, 17, 60): sets[f'{k} directions found from the futures'] = u[:, :k]
odd = np.random.default_rng(1).permutation(B) % 2
for name, f in sets.items():
    f = np.concatenate([np.ones((B, 1)), f], 1); lost = 0
    for t in (0, 1):
        i, j = odd != t, odd == t; A = f[i] * r[i]; k = A.T @ A; k += np.eye(len(k)) * 1e-6 * np.trace(k) / len(k)
        lost += ((b[j] - f[j] @ np.linalg.solve(k, A.T @ (b[i] * r[i]))) ** 2 * w[j][:, None]).sum()
    print(f'{name}: {1 - lost / (b ** 2 * w[:, None]).sum():.3f}')
