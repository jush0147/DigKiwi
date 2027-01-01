import sys, numpy as np; from load import *
W = {}
for f in sys.argv[1].split(','): W.update(boards(f))
K = int(sys.argv[3]); X, T, at = [], [], []
for b, d in steps(sys.argv[2]):
    for j in d:
        if j == 0: continue
        raw, p, h, z = [d[j][i] - d[0][i] for i in range(4)]
        if max(abs(d[j][0]).max(), abs(d[0][0]).max()) > 50: continue
        half = raw + (p.sum(1) + h.sum(1)) / 2; A = np.c_[half, raw, p, h, z]; n = len(A) // K; M = A.reshape(n, K, -1).mean(1); tot = half.sum(); w = W[b][0][j] - W[b][0][0]
        for i in range(n): X.append(np.r_[1, w, M[i]]); T.append((tot - half[i * K:(i + 1) * K].sum()) / (len(half) - K)); at.append(b[0])
X, T = np.array(X), np.array(T); at = np.unique(at, return_inverse=True)[1]; fold = at % 5
def fit(name, c, lam=1e-6):
    r = np.empty(len(T))
    for f in range(5):
        m = fold != f; A = X[m][:, c]; q = np.linalg.solve(A.T @ A + lam * np.eye(len(c)), A.T @ T[m]); r[~m] = T[~m] - X[~m][:, c] @ q
    print(f'{name:44} left over {np.mean(r ** 2):.5f}'); return q
h, raw, p, hh, z = [2], [3], list(range(4, 9)), list(range(9, 14)), list(range(14, 19))
print(len(T), 'var of target', T.var()); fit('word', [0, 1]); print(np.round(fit('word, half', [0, 1] + h), 2)); fit('word, every step', [0, 1] + raw + p + hh)
for i in range(5): fit(f'word, half, look {i}', [0, 1] + h + [z[i]])
print(np.round(fit('word, half, all looks', [0, 1] + h + z), 2)); print(np.round(fit('word, every step, all looks', [0, 1] + raw + p + hh + z), 2))
