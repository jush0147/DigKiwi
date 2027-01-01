import sys, numpy as np; from load import *
W = {}
for f in sys.argv[1].split(','): W.update(boards(f))
Y, P, H, Z, at, w, lock = [], [], [], [], [], [], []; n = 0
for b, d in steps(sys.argv[2]):
    for j in d:
        if j == 0: continue
        r = [d[j][i] - d[0][i] for i in range(4)]; c = [x - x.mean(0) for x in r]
        if max(abs(d[j][0]).max(), abs(d[0][0]).max()) > 50: continue
        Y.append(c[0]); P.append(c[1]); H.append(c[2]); Z.append(c[3]); at += [b[0]] * len(c[0]); w += [W[b][0][j] - W[b][0][0]] * len(c[0]); lock += [n] * len(c[0]); n += 1
Y, P, H, Z = [np.concatenate(x) for x in (Y, P, H, Z)]; at = np.unique(at, return_inverse=True)[1]; w = np.array(w); print(n, 'locks', len(Y))
fold = at % 5
def block(r, k): return r.reshape(-1, k).mean(1).var() * k
def show(name, r): print(f'{name:34} one {r.var():.4f}  mean of 4 {block(r, 4):.4f}  of 8 {block(r, 8):.4f}  of 16 {block(r, 16):.4f}')
show('left in', Y); L = P.sum(1) + H.sum(1); show('whole', Y + L); half = Y + L / 2; show('half', half)
def reg(X, name, k=1):
    r = np.empty(len(Y)); B = lambda a: a.reshape(-1, k, *a.shape[1:]).mean(1)
    for f in range(5):
        m = fold != f; c = np.linalg.lstsq(B(X[m]), -B(Y[m]), rcond=None)[0]; r[~m] = Y[~m] + X[~m] @ c
    show(name + (f' (fit on means of {k})' if k > 1 else ''), r); return c
print(reg(L[:, None], 'best share'))
print(reg(np.c_[P.sum(1), H.sum(1)], 'piece, hole'))
for k in (1, 8): print(np.round(reg(np.c_[P, H], 'every step', k), 2))
