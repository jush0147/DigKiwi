"""local.py FILE BOARDS CAPS  (FILE from `atlas futures`, or a solved .atl for the mean over all futures)
Is a board, against a known future, the sum of short stretches of its surface?
Boards that cover nothing are exactly their nine height steps, so only the length of the stretch is in question.
Every future has its own ridge weights. Fitted on half of the boards and tested on the rest; the ridge is
chosen on the first half of the futures and reported on the second."""
import sys, time, numpy as np
B = int(sys.argv[2])
if sys.argv[1].endswith('.atl'):
    # The solved table itself: the mean over all futures, for every Hold and next hole.
    b = open(sys.argv[1], 'rb').read(); m = int(np.frombuffer(b, '<u8', 1)[0]); t = np.frombuffer(b, '<i2', offset=8 + 8 * m).reshape(m, 2, 7, 10, 10)[:B, 0] / 2048
    o = ~np.eye(10, dtype=bool); x = np.stack([t[:, :, h, o[h]].mean(2) for h in range(10)], 2).reshape(B, 70)[:, np.random.default_rng(2).permutation(70)].astype(np.float32)
else:
    x = np.fromfile(sys.argv[1], '<f4').reshape(-1, B, 8).transpose(1, 0, 2).reshape(B, -1).astype(np.float32)
n = open(sys.argv[3], 'rb').read(); N = len(n) // 12; caps = np.frombuffer(n, '<u8', N)[:B].copy(); w = np.frombuffer(n, '<u4', N, 8 * N)[:B].astype(np.float32)
f = caps.copy()
for j in (10, 20, 40): f |= f >> np.uint64(j)
keep = f == caps; print(f'{keep.mean():.3f} of the boards cover nothing, {w[keep].sum() / w.sum():.3f} of the visits')
caps, w, x = caps[keep], w[keep], x[keep]; B = len(caps)
high = sum(((caps[:, None] >> (np.uint64(10 * r) + np.arange(10, dtype='u8'))) & np.uint64(1)).astype(int) for r in range(6))
assert (high.min(1) == 0).all()
step = np.clip(np.diff(high, axis=1), -4, 4) + 4
gaps = np.stack([(high <= r).sum(1) for r in range(6)], 1)
def windows(k):
    out = []
    for i in range(10 - k):
        c = np.zeros(B, int)
        for t in range(k): c = c * 9 + step[:, i + t]
        u, j = np.unique(c, return_inverse=True); m = np.bincount(j)
        z = np.zeros((B, len(u)), np.float32); z[np.arange(B), j] = 1; out.append(z[:, m >= 8])
    return np.concatenate(out, 1)
rows = np.concatenate([(gaps[:, r:r + 1] == np.arange(1, 11)) for r in range(6)], 1).astype(np.float32); rows = rows[:, rows.sum(0) >= 8]
one = np.ones((B, 1), np.float32); W = {k: windows(k) for k in (1, 2, 3)}
sets = {
    'ten heights': high.astype(np.float32),
    'two columns at a time': W[1],
    'and the gaps left in every row': np.concatenate([W[1], rows], 1),
    'three columns': np.concatenate([W[1], W[2]], 1),
    'three columns and gaps': np.concatenate([W[1], W[2], rows], 1),
    'four columns': np.concatenate([W[1], W[2], W[3]], 1),
    'four columns and gaps': np.concatenate([W[1], W[2], W[3], rows], 1),
}
half = x.shape[1] // 2; odd = np.random.default_rng(1).permutation(B) % 2
for label, v in (('every board alike', np.ones(B, np.float32)), ('by visits', w / w.mean())):
    y = x - (x * v[:, None]).sum(0) / v.sum(); base = (y ** 2 * v[:, None]).sum(0); s = np.sqrt(v)[:, None]; print(label)
    for name, F in sets.items():
        t0 = time.time(); F = np.concatenate([one, F], 1); best = {}
        for t in (0, 1):
            i, j = odd != t, odd == t; A = F[i] * s[i]; K = (A.T @ A).astype(float); R = (A.T @ (y[i] * s[i])).astype(float); e, V = np.linalg.eigh(K); R = V.T @ R; Z = F[j] @ V
            for lam in (1, 10, 100): best[lam] = best.get(lam, 0) + ((y[j] - Z @ (R / (e + lam)[:, None])) ** 2 * v[j][:, None]).sum(0)
        lam = min(best, key=lambda l: best[l][:half].sum()); q = 1 - best[lam][half:].sum() / base[half:].sum()
        print(f'  {name} ({F.shape[1] - 1}): {q:.3f}  ridge {lam}, {time.time() - t0:.0f}s', flush=True)
