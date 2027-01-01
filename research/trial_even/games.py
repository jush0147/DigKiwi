"""games.py FILES..    Lines `seed a b c` of whole games with the same opening: today's Net, with the two improvements of the trials, and with these but none before lock 20. The registered reading."""
import sys, numpy as np
X = {}; SEEN = {'27243742998911558', '491418416084382860'}  # played in the dry run before the test
for f in sys.argv[1:]:
    for l in open(f):
        p = l.split()
        if len(p) == 4 and p[0] not in SEEN: assert p[0] not in X; X[p[0]] = [int(v) for v in p[1:]]
A = np.array(list(X.values())); n = len(A); rng = np.random.default_rng(1); I = rng.multinomial(n, np.ones(n) / n, 10000)
print(n, 'openings; mean', A.mean(0).round(3), 'sd', A.std(0, ddof=1).round(2))
for name, i, j in (('MAIN 1: improved less today', 1, 0), ('MAIN 2: none before lock 20 less improved', 2, 1), ('none before lock 20 less today', 2, 0)):
    d = A[:, i] - A[:, j]; lo, hi = np.percentile(I @ d / n, [2.5, 97.5]); print(f'{name}: {d.mean():+.3f} [{lo:+.3f}, {hi:+.3f}], fewer/same/more {(d < 0).sum()}/{(d == 0).sum()}/{(d > 0).sum()}')
for k in (165, 170, 175, 180): print(f'  within {k}:', *((A <= k).sum(0)))
