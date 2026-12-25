"""fit_b.py OUT.txt FILE..   Numbers of opus_b or opus_c that agree best with the network. The last file is only for the test.
FILEs come from `arena tables NET LOCKS SEED FILE NAME`. Weighted ridge regression by conjugate gradients."""
import os, sys, time, numpy as np, torch
STEP = 0.02
def load(f):
    a = np.fromfile(f, np.uint8).reshape(-1, 376)
    return torch.tensor(a[:, :8].copy().view('<f4')), torch.tensor(a[:, 8:].copy().view('<u2').astype(np.int32))
def share(y, w, p):
    m = lambda x: (w * x).sum() / w.sum()
    return float(1 - (m((y - p) ** 2) - m(y - p) ** 2) / (m(y * y) - m(y) ** 2))
if __name__ == '__main__':
    out, files = sys.argv[1], sys.argv[2:]; clock = time.time()
    D = [load(f) for f in files]; N = int(open(out, 'rb').seek(0, 2)); K = N + 129
    c = sum(float((d[0][:, 1] * d[0][:, 0]).sum()) for d in D[:-1]) / sum(float(d[0][:, 1].sum()) for d in D[:-1])
    go = lambda b, X: torch.nn.functional.embedding_bag(X, b[:, None], mode='sum')[:, 0]
    def back(X, r):
        g = torch.zeros(K, dtype=torch.float64)
        for x, q in zip(X.split(50000), r.split(50000)):
            g += torch.zeros(K).index_add_(0, x.flatten(), q[:, None].expand(-1, x.shape[1]).flatten())
        g[N] = 0
        return g
    def normal(b):
        return sum(back(X, Y[:, 1] * go(b.float(), X)) for Y, X in D[:-1]) + L * b
    # Conjugate gradients, scaled by how often each number is used.
    L = 20.
    M = 1 / (sum(back(X, Y[:, 1]) for Y, X in D[:-1]) + L)
    r = sum(back(X, Y[:, 1] * (Y[:, 0] - c)) for Y, X in D[:-1]); b = torch.zeros(K, dtype=torch.float64); z = M * r; d = z.clone(); rz = r @ z
    (Yt, Xt), (Yl, Xl) = D[-1], D[0]
    for i in range(400):
        q = normal(d); a = rz / (d @ q); b += a * d; r -= a * q; z = M * r; new = r @ z; d = z + new / rz * d; rz = new
        late = time.time() - clock > float(os.environ.get('LONG', 60))
        if i % 10 == 9 or late: print('%3.0f s, step %d: explains %.2f%%, on other boards %.2f%%' % (time.time() - clock, i + 1, 100 * share(Yl[:, 0], Yl[:, 1], go(b.float(), Xl)), 100 * share(Yt[:, 0], Yt[:, 1], go(b.float(), Xt))), flush=True)
        if late: break
    b = b.float(); q = torch.round(b[:N] / STEP).clamp(-46, 46).int(); print('cut off:', int(((b[:N] / STEP).abs() > 47).sum()))
    z = torch.cat([q * STEP, torch.zeros(1), b[N + 1:]]); print('as characters %.2f%%' % (100 * share(Yt[:, 0], Yt[:, 1], go(z, Xt))))
    open(out, 'wb').write(bytes((q + 79).tolist()))
