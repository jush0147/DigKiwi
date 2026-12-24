"""read.py  Pieces needed when the player may choose the order, from data/order.csv and data/real-WIDTH.csv."""
import collections, os, numpy as np
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data'); G = collections.defaultdict(dict); N = collections.defaultdict(dict)
for l in open(f'{D}/order.csv'): v = l.strip().split(','); G[v[0]][v[1]] = int(v[3]); N[v[0]][v[1]] = list(map(int, v[4:]))
for w in (600, 3000):
    for l in open(f'{D}/real-{w}.csv'): v = l.strip().split(','); G[f'real-{w}'][v[0]] = int(v[2])
q = lambda x: '[%.2f, %.2f]' % tuple(np.percentile(x, [2.5, 97.5]))
for w in (600, 3000):
    R = ['real', 'hold0', 'hold1', 'hold2', 'hold3', 'hold4', 'bag', 'free']; K = sorted(set.intersection(*(set(G[f'{r}-{w}']) for r in R)))
    A = {r: np.array([G[f'{r}-{w}'][k] for k in K], float) for r in R}; B = np.random.default_rng(1).integers(0, len(K), (4000, len(K))); M = {r: a[B].mean(1) for r, a in A.items()}
    print(f'width {w}, {len(K)} games, failed {sum((a >= 200+40).sum() for a in A.values())}')
    for r in R:
        n = np.array([N[f'{r}-{w}'][k] for k in K]).mean(0) if r != 'real' else None
        print(f'  {r:6} {A[r].mean():.2f} saves {(A["real"] - A[r]).mean():.2f} {q(M["real"] - M[r])}  r with real {np.corrcoef(A["real"], A[r])[0, 1]:.2f}', '' if n is None else 'setups by IOTSZJL ' + ' '.join('%.1f' % x for x in n[:7]))
    m = {r: a.mean() for r, a in A.items()}; print(f'  share of the order: {(m["real"] - m["bag"]) / (m["real"] - m["free"]):.1%}', q(100 * (M['real'] - M['bag']) / (M['real'] - M['free'])))
