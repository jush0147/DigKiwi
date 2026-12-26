"""pilot.py FILE..   Endless races by player: pieces per 100 rows, raw and with the luck of the reveals taken off. The error is from race to race.
The first player is the control. SHARE of the luck goes off in the comparison; any fixed share is fair, 0.7 leaves the least noise in the trial races."""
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
SHARE = .7; keys = list(G); D = {}
for k in keys: v = np.array(G[k]); n = len(v); I = rng.integers(0, n, (20000, n)); D[k] = 100 * v[:, 1][I].sum(1) / (v[:, 2] - SHARE * v[:, 6])[I].sum(1), 100 * v[:, 1].sum() / (v[:, 2] - SHARE * v[:, 6]).sum()
for k in keys: x, m = D[k]; y, c = D[keys[0]]; print(f'{k:28} {m:.2f} [{np.percentile(x, 2.5):.2f}, {np.percentile(x, 97.5):.2f}]' + ('' if k == keys[0] else f', minus the control {m - c:+.2f} [{np.percentile(x - y, 2.5):+.2f}, {np.percentile(x - y, 97.5):+.2f}]'))
