"""after.py tail.csv.gz     After the fact: does the 1.54 times rest on a few groups? And, only roughly, against step ten's trials (other seeds)."""
import sys, gzip, numpy as np
def read(f):
    G = {}
    for l in gzip.open(f, 'rt'):
        v = l.strip().split(','); G.setdefault(v[0], {})[v[1]] = v
    for g in G.values(): assert len(g) == 3 and list(g)[:2] == ['start', 'plain']
    return np.array([[[float(x) for x in v[11:]] for n, v in g.items() if n != 'start'] for g in G.values()])
A = read(sys.argv[1])
for t in (156, 155, 154):
    a, b = A[:, 0, 12 - 156 + t], A[:, 1, 12 - 156 + t]; q = lambda k: b[k].mean() / a[k].mean(); n = len(a); every = np.ones(n, bool); one = [q(np.arange(n) != i) for i in range(n)]
    print(f'<= {t}: all {q(every):.2f}; halves {q(np.arange(n) < n // 2):.2f}, {q(np.arange(n) >= n // 2):.2f}; without any one group {min(one):.2f} to {max(one):.2f}; without the best three of the new player {q(~np.isin(np.arange(n), np.argsort(-b)[:3])):.2f}, of the usual one {q(~np.isin(np.arange(n), np.argsort(-a)[:3])):.2f}; better in {(b > a).sum()} of {(a != b).sum()} groups; effective groups {a.sum() ** 2 / (a ** 2).sum():.0f}, {b.sum() ** 2 / (b ** 2).sum():.0f}')
