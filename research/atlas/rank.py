"""rank.py FILE BOARDS CAPS  How many numbers per board, and per future, rebuild what `atlas futures` wrote.
Directions come from one half of the futures and are tested on the other half."""
import sys, numpy as np
B = int(sys.argv[2]); x = np.fromfile(sys.argv[1], '<f4').reshape(-1, B, 8)
n = open(sys.argv[3], 'rb').read(); N = len(n) // 12; w = np.sqrt(np.frombuffer(n, '<u4', N, 8 * N)[:B].astype(float))
x = x.transpose(1, 0, 2).astype(float)
# Only differences between boards decide a move: take out the visit-weighted mean of every future.
x -= (x * (w ** 2)[:, None, None]).sum(0) / (w ** 2).sum()
half = x.shape[1] // 2
a, b = [(y.reshape(B, -1) * w[:, None]) for y in (x[:, :half], x[:, half:])]
u, s, _ = np.linalg.svd(a, full_matrices=False)
total = (b ** 2).sum()
print(f'{B} boards, {a.shape[1]} futures to find the directions, {b.shape[1]} others to test, sd {np.sqrt(total / b.shape[1] / (w ** 2).sum()):.3f} rows')
flat = a.mean(1); flat /= np.linalg.norm(flat)
m = a.mean(1)[:, None] ; print('one value per board, whatever comes next: %.3f' % (1 - ((b - m) ** 2).sum() / total))
p = np.cumsum(((u.T @ b) ** 2).sum(1)) / total
for k in (1, 2, 3, 5, 8, 12, 20, 30, 50, 80, 120, 200):
    if k <= len(p): print(f'{k} numbers per board: {p[k-1]:.3f}')
