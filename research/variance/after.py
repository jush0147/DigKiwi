"""Not registered. What would perfect knowledge of the spread be worth at a near tie? Usage: after.py research/variance/results"""
import sys; sys.argv = sys.argv[:2]
import io, contextlib, numpy as np
with contextlib.redirect_stdout(io.StringIO()): exec(open('research/variance/read.py').read())
n = X.shape[1] // 2; g = 184 * len(X) / tried
def true(i, k):
    (m1, v1, *_), (m2, v2, *_) = half(range(n), k), half(range(n, 2 * n), k)
    m1, v1, m2, v2 = (x[i] for x in (m1, v1, m2, v2)); c = lambda a, b: np.mean(a * b)
    return c(m1, m2), c(v1, v2), (c(m1, v2) + c(m2, v1)) / 2      # true second moments: noise of the halves cancels
def worth(i, k):
    mm, vv, mv = true(i, k); mm, vv = max(mm, 1e-9), max(vv, 0)
    a, b = W; s = np.sqrt(max(a * a * mm + b * b * vv + 2 * a * b * mv, 0)); aim = (a * mm + b * mv) / np.sqrt(mm)
    return np.sqrt(2 / np.pi) * (s - aim) / 2                      # best of two by the whole score, against best by the mean; roughly normal
for k, name in ((0, '10 locks'), (1, '20 locks')):
    mm, vv, mv = true(np.arange(len(X)), k)
    print(f'{name}: true sd of the mean {mm ** .5:.3f}, of the variance {vv ** .5:.3f}, correlation {mv / (mm * vv) ** .5:+.2f}; in log chance the mean weighs {W[0] * mm ** .5:.3f}, the variance {W[1] * vv ** .5:.3f}')
    print('  perfect knowledge, log chance per near tie', ci(lambda i: worth(i, k)), '; times over a game', ci(lambda i: np.exp(g * worth(i, k))))
