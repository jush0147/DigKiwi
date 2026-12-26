"""pilot.py FILE..   Endless races by player: pieces per 100 rows, raw and with the luck of the reveals taken off. The error is from race to race."""
import sys, numpy as np
from collections import defaultdict
G = defaultdict(list)
for f in sys.argv[1:]:
    for l in open(f):
        v = l.strip().split(',')
        if len(v) == 9: G[v[0]].append([float(x) for x in v[1:]])
rng = np.random.default_rng(1)
for k, v in G.items():
    v = np.array(v); n = len(v); locks, rows, boxed, runs, other, won, sec = v[:, 1:].T
    p = 100 * locks.sum() / rows.sum(); q = 100 * locks.sum() / (rows - won).sum()
    I = rng.integers(0, n, (4000, n)); a = 100 * locks[I].sum(1) / rows[I].sum(1); b = 100 * locks[I].sum(1) / (rows - won)[I].sum(1)
    print(f'{k:28} {n:4} races, {locks.sum():7.0f} locks: raw {p:.2f} +- {a.std():.2f}, without luck {q:.2f} +- {b.std():.2f} [{np.percentile(b, 2.5):.2f}, {np.percentile(b, 97.5):.2f}]; boxed {boxed.sum():.0f}, {runs.sum() / locks.sum():.1f} playouts and {1000 * sec.sum() / locks.sum():.0f} ms a lock, other than the base in {other.sum() / locks.sum():.3f}')
