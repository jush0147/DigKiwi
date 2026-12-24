"""split.py TAUGHT.atl CAPS OUT.atl BOARDS WIDTH
Rebuilds a taught table as a sum of scores of short stretches of the surface, WIDTH columns at a time, and writes
that sum for the first BOARDS boards, most of them never seen in the fit. One set of scores per Hold and next hole
from the mean over the second hole, one per second hole from the mean over the rest."""
import sys, numpy as np
b = open(sys.argv[1], 'rb').read(); m = int(np.frombuffer(b, '<u8', 1)[0]); t = np.frombuffer(b, '<i2', offset=8 + 8 * m).reshape(2 * m, 700)
raw = open(sys.argv[2], 'rb').read(); N = len(raw) // 12; M, width = int(sys.argv[4]), int(sys.argv[5])
caps = np.frombuffer(raw, '<u8', N)[:M]; count = np.frombuffer(raw, '<u4', N, 8 * N)[:M].astype(np.float32)
assert (caps[:m] == np.frombuffer(b, '<u8', m, 8)).all()
COL = np.uint64(sum(1 << 10 * r for r in range(6)))
both = np.zeros(2 * M, '<u8'); both[::2] = caps
for x in range(10): both[1::2] |= (caps >> np.uint64(x) & COL) << np.uint64(9 - x)
f = both.copy()
for j in (10, 20, 40): f |= f >> np.uint64(j)
bits = lambda c: np.stack([sum(((c >> np.uint64(10 * r + x)) & np.uint64(1)).astype(np.int16) for r in range(6)) for x in range(10)], 1)
high, under = bits(f), bits(f ^ both)
step = np.clip(np.diff(high, axis=1), -4, 4) + 4; gaps = np.stack([(10 - ((both[:, None] >> (np.uint64(10 * r) + np.arange(10, dtype='u8'))) & np.uint64(1)).sum(1)).astype(int) for r in range(6)], 1)
train = np.arange(2 * M) < 2 * m; test = np.random.default_rng(1).permutation(m).repeat(2)[:2 * m] % 5 == 0; fit = np.arange(2 * m)[~test]; test = np.arange(2 * m)[test]
cols = []
def add(code, size):
    k = np.bincount(code[fit], minlength=size); cols.extend((code, v) for v in np.flatnonzero(k >= 16))
for k in range(1, width):
    for i in range(10 - k):
        c = np.zeros(2 * M, int)
        for j in range(k): c = c * 9 + step[:, i + j]
        add(c, 9 ** k)
for r in range(6): add(gaps[:, r], 11)
for x in range(10): add(under[:, x].astype(int), 7)
def make(i): 
    F = np.ones((len(i), len(cols) + 1), np.float32)
    for n, (c, v) in enumerate(cols): F[:, n + 1] = c[i] == v
    return F
w = np.sqrt(np.repeat(count[:m], 2)); y = t.reshape(2 * m, 70, 10).astype(np.float32) / 2048
h = np.arange(70) % 10; on = (h[:, None] != np.arange(10)); y[:, ~on] = np.nan
A = np.nanmean(y, 2); rest = np.nanmean(y - A[:, :, None], 1); goal = np.concatenate([A, rest], 1); off = goal[fit].mean(0)
F = make(fit) * w[fit, None]; K = (F.T @ F).astype(float) + np.eye(F.shape[1]); W = np.linalg.solve(K, (F.T @ ((goal[fit] - off) * w[fit, None])).astype(float)).astype(np.float32); del F
P = make(test) @ W + off; full = P[:, :70, None] + P[:, None, 70:]; v = (w[test] ** 2)[:, None, None]; q = y[test]; ok = ~np.isnan(q)
mean = np.nansum(q * v, 0) / v.sum(0); e = np.where(ok, q - full, 0); d = np.where(ok, q - mean, 0)
print(f'{len(cols)} stretches, unseen boards: rebuilds {1 - (e ** 2 * v).sum() / (d ** 2 * v).sum():.3f}, off by {np.sqrt((e ** 2 * v).sum() / (ok * v).sum()):.3f} rows')
with open(sys.argv[3], 'wb') as g:
    g.write(np.uint64(M).tobytes()); g.write(caps.astype('<u8').tobytes())
    for i in range(0, 2 * M, 20000):
        P = make(np.arange(i, min(i + 20000, 2 * M))) @ W + off
        g.write(np.round(np.clip(P[:, :70, None] + P[:, None, 70:], -15, 15) * 2048).astype('<i2').tobytes())
