"""grade.py FILE..     Rows a lock, luck taken off, of the players of `endless`, each file one process and its own games. Everything as a share of the pace of `plain`; 95% by drawing whole processes again.
A lost game costs twenty rows. Only whole rounds count, so that the clock favours nobody."""
import sys, numpy as np
P = []
for f in sys.argv[1:]:
    rows = [l.rstrip('\n').split(',') for l in open(f) if l.endswith('\n')]; names = list(dict.fromkeys(r[0] for r in rows)); n = min(sum(r[0] == k for r in rows) for k in names)
    P.append({k: np.array([[float(x) for x in r[1:]] for r in rows if r[0] == k][:n]) for k in names})
names = list(P[0]); rng = np.random.default_rng(1); W = rng.multinomial(len(P), np.ones(len(P)) / len(P), 20000)
def pace(k, beta): # sums a process: rows, locks
    a = np.array([[(p[k][:, 0] - beta * p[k][:, 1]).sum() - 20 * p[k][:, 2].sum(), 100 * len(p[k]) - p[k][:, 2].sum()] for p in P]); s = W @ a
    return a[:, 0].sum() / a[:, 1].sum(), s[:, 0] / s[:, 1], a[:, 1].sum()
print(len(P), 'processes')
for beta in (1, 0):
    m0, b0, _ = pace('plain', beta); print('luck taken off' if beta else 'luck left in')
    for k in names:
        m, b, n = pace(k, beta); d = 100 * (b / b0 - 1); print(f'  {k:6s} {n:9.0f} locks, {m:.5f} rows a lock' + ('' if k == 'plain' else f'; against plain {100 * (m / m0 - 1):+.3f}% [{np.percentile(d, 2.5):+.3f}, {np.percentile(d, 97.5):+.3f}], error {d.std():.3f}'))
print('lost', {k: int(sum(p[k][:, 2].sum() for p in P)) for k in names}, '; seconds a lock', {k: round(sum(p[k][:, 3].sum() for p in P) / sum(100 * len(p[k]) for p in P), 3) for k in names})
