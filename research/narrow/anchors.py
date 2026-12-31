#!/usr/bin/env python3
"""The structure of the ten-column judge, and the files for JUDGE_RANK.
anchors.py BOARDS MATRIX SETTINGS OUT_DIR : MATRIX is setting x board, float32, milli-rows.
A board's r numbers are its mean price and its best r - 1 products, both measured in 300 fixed settings. The price in any other
setting is a sum of the r numbers, fitted on 600 boards. Tried on boards and settings that took no part."""
import sys, re, numpy as np
caps = [l.strip() for l in open(sys.argv[1])]; b = len(caps); D = sys.argv[4]
S = [[int(x) for x in re.findall(r'\d+', l)] for l in open(sys.argv[3]) if '[' in l]
M = np.fromfile(sys.argv[2], 'f4').reshape(-1, b).T.astype(float) / 1000
C = M - M.mean(0); one = C.mean(1); R = C - one[:, None]
print(f'{b} boards, {M.shape[1]} settings; between boards: one number {one.std():.4f}, rest {R.std():.4f} rows')
s = np.cumsum(np.linalg.svd(R, compute_uv=False) ** 2); print('best products, share of the rest:', {r: float(round(s[r - 1] / s[-1], 3)) for r in (1, 2, 3, 5, 10, 15, 20, 30, 50, 100)})
rng = np.random.default_rng(1); anchor = np.sort(rng.permutation(M.shape[1])[:300]); other = np.setdiff1d(np.arange(M.shape[1]), anchor); test = np.arange(2000, b)
A = M[:2000][:, anchor]; A = A - A.mean(0); A = A - A.mean(1)[:, None]; V = np.linalg.svd(A, full_matrices=False)[2]
open(f'{D}/refs.txt', 'w').write('\n'.join(caps[:600])); open(f'{D}/anchors.txt', 'w').write('\n'.join(' '.join(map(str, S[i])) for i in anchor))
for r in (1, 2, 3, 6, 11, 21, 41):
    W = np.vstack([np.full(300, 1 / 300), V[:r - 1]]); N = M[:, anchor] @ W.T; X = np.c_[np.ones(600), N[:600]]; P = np.linalg.pinv(X)
    E = M[np.ix_(test, other)] - np.c_[np.ones(len(test)), N[test]] @ (P @ M[np.ix_(np.arange(600), other)])
    print(f'{r} numbers a board, unseen boards and settings: share {1 - (E - E.mean(0)).var() / R[np.ix_(test, other)].var():.3f}')
    P.astype('f4').tofile(f'{D}/fit{r}.bin'); W.astype('f4').tofile(f'{D}/mix{r}.bin')
