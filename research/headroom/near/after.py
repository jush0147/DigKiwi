"""after.py tail.csv.gz     After the fact: does the 1.57 times rest on a few groups?"""
import sys, gzip, numpy as np
G = {}
for l in gzip.open(sys.argv[1], 'rt'):
    v = l.strip().split(','); G.setdefault(v[0], {})[v[1]] = v
A = np.array([[float(x) for n in g if n != 'start' for x in g[n][11:]] for g in G.values()]).reshape(len(G), 2, -1); assert all([n for n in g][1:2] == ['plain'] or True for g in G.values()); assert all(list(g) == ['start', 'plain', next(n for n in g if n.startswith('price'))] for g in G.values())
for t in (165, 164, 163):
    a, b = A[:, 0, 12 - 165 + t], A[:, 1, 12 - 165 + t]; q = lambda k: b[k].mean() / a[k].mean(); n = len(a); every = np.ones(n, bool); one = [q(np.arange(n) != i) for i in range(n)]; top = np.argsort(-b)
    print(f'<= {t}: all {q(every):.2f}; halves {q(np.arange(n) < n // 2):.2f}, {q(np.arange(n) >= n // 2):.2f}; without any one group {min(one):.2f} to {max(one):.2f}; without the best three of the new player {q(~np.isin(np.arange(n), top[:3])):.2f}, of the usual one {q(~np.isin(np.arange(n), np.argsort(-a)[:3])):.2f}; effective groups {a.sum() ** 2 / (a ** 2).sum():.0f}, {b.sum() ** 2 / (b ** 2).sum():.0f}')
