"""tail_after.py FILE..     After the registered reading of `tail.py`: how fragile is the ratio at <=156? Halves, groups left out, another interval, and what it means an hour."""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import tail
G = tail.read(sys.argv[1:]); K = list(G); n = [x for x in G[K[0]] if x != 'start']; a, b = [np.array([float(G[k][x][23]) for k in K]) for x in n]; m = len(K); A = np.arange(m); r = lambda I: b[I].mean() / a[I].mean()
print(f'{m} groups; {r(A):.2f} times; first half {r(A[:m // 2]):.2f}, second half {r(A[m // 2:]):.2f}; one group left out {min(r(np.delete(A, i)) for i in A):.2f} to {max(r(np.delete(A, i)) for i in A):.2f}; without the three best groups of the new player {r(np.argsort(b)[:-3]):.2f}; ahead in {(b > a).sum()} groups')
W = np.random.default_rng(3).integers(0, m, (20000, m)); q = b[W].mean(1) / a[W].mean(1); se = lambda a, b: np.sqrt(np.mean((b / b.mean() - a / a.mean()) ** 2) / len(a)); L, s = np.log(r(A)), se(a, b)
T = np.array([(np.log(b[w].mean() / a[w].mean()) - L) / se(a[w], b[w]) for w in W]); lo, hi = np.percentile(T, [2.5, 97.5]); print(f'redrawn below 1: {(q < 1).mean():.2%}; interval from redrawn t values [{np.exp(L - hi * s):.2f}, {np.exp(L - lo * s):.2f}]; largest share of one group {b.max() / b.sum():.0%} (new), {a.max() / a.sum():.0%} (plain)')
print(f'one in {1 / a.mean() / 1e6:.0f} million games plain, one in {1 / b.mean() / 1e6:.0f} million with the new player from the line on')
