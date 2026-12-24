"""read.py joker.csv  Pieces saved by every joker rule, paired over the same games."""
import sys, collections, numpy as np
G = collections.defaultdict(dict)
for l in open(sys.argv[1]): r, p, h, n = l.strip().split(','); G[r][p] = int(n)
K = sorted(set.intersection(*(set(v) for v in G.values()))); rng = np.random.default_rng(1); B = rng.integers(0, len(K), (4000, len(K)))
A = {r: np.array([v[k] for k in K], float) for r, v in G.items()}; q = lambda x: '[%.2f, %.2f]' % tuple(np.percentile(x[B].mean(1), [2.5, 97.5]))
print(len(K), 'games, real', A['real'].mean(), 'failed', sum((a >= 999).sum() for a in A.values()))
for r in A: d = A['real'] - A[r]; print(f'{r:10} mean {A[r].mean():.2f} saves {d.mean():.2f} {q(d)}')
for k in ('JOKER', 'DIGGER'):
    if k + 'O' in A:
        s = sum(A['real'] - A[k + p] for p in 'ITSZJL'); d = A['real'] - A[k + 'O'] - s; print(k, 'the six others alone add up to %.2f; O minus that %.2f %s' % (s.mean(), d.mean(), q(d)))
