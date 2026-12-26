"""games.py A.csv B.csv   Whole 100L games of two players on the same starts (`game`): B minus A, plain and with the luck of the reveals taken off."""
import sys, numpy as np
def load(f): return {int(v[0]): [float(x) for x in v[1:17]] for v in (l.strip().split(',') for l in open(f)) if len(v) in (17, 19)}
a, b = load(sys.argv[1]), load(sys.argv[2]); k = sorted(set(a) & set(b)); A, B = np.array([a[x] for x in k]), np.array([b[x] for x in k]); n = len(k)
print(n, 'starts;', len(a) + len(b) - 2 * n, 'games without a partner; topped out', (A[:, 0] == 999).sum(), (B[:, 0] == 999).sum()); ok = (A[:, 0] < 999) & (B[:, 0] < 999); A, B = A[ok], B[ok]; n = len(A)
rng = np.random.default_rng(1); I = rng.integers(0, n, (20000, n))
for name, x in (('A', A), ('B', B)): print(name, f'mean {x[:, 0].mean():.2f}, sd {x[:, 0].std(ddof=1):.2f}, best {x[:, 0].min():.0f}, at most 170: {(x[:, 0] <= 170).sum()}, at most 175: {(x[:, 0] <= 175).sum()}, {x[:, 1].mean():.0f} s a game, {x[:, 1].sum() / x[:, 0].sum():.2f} s a lock, chosen by trying {x[:, -1].mean():.0f}')
# A row won by luck saves 1 / .54 pieces. SHARE is fixed as in pilot.py.
luck = lambda x: x[:, 3:15].sum(1) / .54
for share in (0, .7, 1):
    d = B[:, 0] - A[:, 0] + share * (luck(B) - luck(A)); m = d[I].mean(1); print(f'luck off {share}: B minus A {d.mean():+.2f} [{np.percentile(m, 2.5):+.2f}, {np.percentile(m, 97.5):+.2f}], sd {d.std(ddof=1):.2f}')
