"""tune.py BATCH_RESULTS DENSE_LEAF_RESULTS   The settings tried for the player that sees ahead, all with public knowledge only, against V2 Wide 48 Net on the same seeds."""
import glob, sys
import numpy as np
S = [l.strip() for l in open('research/atlas/seeds-tune.txt')]
A = {}
for f in glob.glob(sys.argv[2] + '/*.csv'):
    for l in open(f):
        v = l.split(','); A.setdefault(f.split('/')[-1].rsplit('-', 1)[0], {})[v[0]] = int(v[1])
B = {}; T = {}
for f in sorted(glob.glob(sys.argv[1] + '/glimpse-tune-*/games.csv')):
    L = [l.strip().split(',') for l in open(f)]; n = f.split('/')[-2][13:]
    B[n] = {v[0]: int(v[1]) for v in L}; T[n] = np.mean([float(v[2]) for v in L])
g = lambda d: np.array([d[s] for s in S], float); ref = g(A['dense'])
for a in ('plain', 'narrow', 'dense'): print('%-16s mean %.2f' % (a, g(A[a]).mean()))
for n in sorted(B, key=lambda n: g(B[n]).mean()):
    y = g(B[n]); d = y - ref; print('%-16s mean %.2f  against V2 Wide 48 Net %+.2f ± %.2f  died %d  cpu %.0f s a game' % (n, y.mean(), d.mean(), 1.96 * d.std(ddof=1) / len(d) ** .5, (y == 999).sum(), T[n]))
