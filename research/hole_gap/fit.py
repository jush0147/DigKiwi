"""fit.py FILES..  Extra setups of the second hole by distance, with additive column effects, per board.
cost = sum over i of P(setups >= i), so it is truncated at SETUPS+1. Bootstrap over boards."""
import sys, numpy as np, collections
rows = [l.strip().split(',') for f in sys.argv[1:] for l in open(f)]
D = collections.defaultdict(dict)
for r in rows: D[r[0], int(r[1])][int(r[2]), int(r[3])] = list(map(float, r[4:]))
pairs = [(a, b) for a in range(10) for b in range(10) if a != b]
def design():
    X = np.zeros((90, 10 + 9 + 2))
    for i, (a, b) in enumerate(pairs):
        X[i, a] = 1
        if b: X[i, 9 + b] = 1
        d = abs(a - b)
        if d <= 2: X[i, 18 + d] = 1
    return np.linalg.pinv(X)[[19, 20]]
W = design()
boards = sorted({k[0] for k in D if all((k[0], m) in D for m in range(4))}); rng = np.random.default_rng(1)
print(len(boards), 'boards')
names = ['real', 'uncover', 'placebo', 'unwall']
for bag, tag in ((0, 'any order'), (1, 'seven-bag')):
    E = np.zeros((len(boards), 4, 2)); lev = np.zeros((len(boards), 4))
    for i, b in enumerate(boards):
        for m in range(4):
            v = np.array([D[b, m][p] for p in pairs]); n = v.shape[1] // 2
            y = v[:, bag * n:(bag + 1) * n].sum(1); E[i, m] = W @ y; lev[i, m] = y.mean()
    B = rng.integers(0, len(boards), (4000, len(boards)))
    print(tag)
    for m in range(4):
        s = f'  {names[m]:8} mean setups {lev[:, m].mean():.3f}'
        for j in (0, 1):
            q = np.percentile(E[B, m, j].mean(1), [2.5, 97.5]); s += f'  d={j+1}: {E[:, m, j].mean():+.4f} [{q[0]:+.4f},{q[1]:+.4f}]'
        if m:
            r = 1 - E[B, m, 0].mean(1) / E[B, 0, 0].mean(1); q = np.percentile(r, [2.5, 97.5])
            s += f'  removes {1 - E[:, m, 0].mean() / E[:, 0, 0].mean():.0%} [{q[0]:.0%},{q[1]:.0%}]'
        print(s)
    print('  boards with d=1 effect above 0: %.0f%%' % (100 * (E[:, 0, 0] > 0).mean()))
