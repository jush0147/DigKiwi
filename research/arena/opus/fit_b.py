"""fit_b.py OUT.txt FILE..   Numbers of opus_b that agree best with the network. The last file is only for the test.
FILEs come from `arena tables NET LOCKS SEED FILE`. Weighted ridge regression by conjugate gradients."""
import sys, time, numpy as np, torch
STEP, T = 0.025, torch.float32
def load(f):
    a = np.fromfile(f, np.uint8).reshape(-1, 248)
    return torch.tensor(a[:, :8].copy().view('<f4')), torch.tensor(a[:, 8:].copy().view('<u2').astype(np.int32))
def share(y, w, p):
    m = lambda x: (w * x).sum() / w.sum()
    return float(1 - (m((y - p) ** 2) - m(y - p) ** 2) / (m(y * y) - m(y) ** 2))
if __name__ == '__main__':
    out, files = sys.argv[1], sys.argv[2:]; clock = time.time()
    D = [load(f) for f in files]; N = int(open(out, 'rb').seek(0, 2)); K = N + 129
    Y, X = torch.cat([d[0] for d in D[:-1]]), torch.cat([d[1] for d in D[:-1]]); w = Y[:, 1]; c = (w * Y[:, 0]).sum() / w.sum(); y = Y[:, 0] - c
    zero = lambda b: b.index_fill(0, torch.tensor([N]), 0.)
    go = lambda b, X=X: torch.nn.functional.embedding_bag(X, b[:, None], mode='sum')[:, 0]
    def back(r):
        return zero(torch.zeros(K).index_add_(0, X.flatten(), r[:, None].expand(-1, X.shape[1]).flatten()))
    L = 20.; b = torch.zeros(K); r = back(w * y); d = r.clone(); rr = r @ r
    for i in range(400):
        q = back(w * go(d)) + L * d; a = rr / (d @ q); b += a * d; r -= a * q; new = r @ r; d = r + new / rr * d; rr = new
        if i % 25 == 24: print('%3.0f s, step %d: explains %.2f%%, on other boards %.2f%%' % (time.time() - clock, i + 1, 100 * share(y, w, go(b)), 100 * share(D[-1][0][:, 0], D[-1][0][:, 1], go(b, D[-1][1]))), flush=True)
        if time.time() - clock > float(__import__('os').environ.get('LONG', 60)): break
    q = torch.round(b[:N] / STEP).clamp(-46, 47).int(); print('cut off:', int(((b[:N] / STEP).abs() > 47).sum()))
    z = torch.cat([q * STEP, torch.zeros(1), b[N + 1:]]); print('as characters %.2f%%' % (100 * share(D[-1][0][:, 0], D[-1][0][:, 1], go(z, D[-1][1]))))
    open(out, 'wb').write(bytes((q + 79).tolist()).replace(b'\x7f', b'~'))
