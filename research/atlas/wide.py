"""wide.py BATCH_RESULTS DENSE_LEAF_RESULTS   Every next piece counted instead of sampled, wider and deeper, and the repaired arm."""
import glob, sys
import numpy as np
S = [l.strip() for l in open('research/atlas/seeds-nest.txt')]
def read(pattern):
    d = {}
    for f in glob.glob(pattern):
        for l in open(f): v = l.split(','); d[v[0]] = (int(v[1]), float(v[2]) if len(v) == 3 else 0)
    return d
B = sys.argv[1]; D = {n: {**read('%s/glimpse-%s/games.csv' % (B, n)), **read('%s/glimpse-%s-*/games.csv' % (B, n))} for n in ('nest-one', 'nest-two', 'nest-twowide', 'nest-twofair', 'nest-six', 'nest-sixfair', 'wide-onewide', 'wide-onehuge', 'wide-two512', 'wide-two1024', 'wide-three', 'wide-three512', 'wide-sixfill', 'wide-fairfill')}
D['shipped'] = read('%s/dense-*.csv' % sys.argv[2]); D['narrow'] = read('%s/narrow-*.csv' % sys.argv[2])
rng = np.random.default_rng(6)
def diff(a, b, seeds):
    x = np.array([D[a][s][0] - D[b][s][0] for s in seeds], float); m = x[rng.integers(0, len(x), (4000, len(x)))].mean(1); return x.mean(), *np.percentile(m, (2.5, 97.5))
for n in D:
    if n == 'wide-fairfill': continue
    y = np.array([D[n][s][0] for s in S], float); print('%-14s mean %.2f sd %.2f best %d <=175 %d <=170 %d died %d cpu %.0f s  against shipped %+.2f [%+.2f, %+.2f]' % (n, y.mean(), y.std(ddof=1), y.min(), (y <= 175).sum(), (y <= 170).sum(), (y == 999).sum(), np.mean([D[n][s][1] for s in S]), *diff(n, 'shipped', S)))
T = [s for i, s in enumerate(S, 1) if i % 3 == 0]; assert set(D['wide-fairfill']) == set(T) and len(T) == 128
for n in ('nest-sixfair', 'wide-fairfill', 'nest-six', 'nest-twofair', 'shipped'): print('on %d seeds %-14s mean %.2f' % (len(T), n, np.mean([D[n][s][0] for s in T])))
for a, b, s in (('wide-fairfill', 'nest-sixfair', T), ('wide-fairfill', 'nest-six', T), ('wide-fairfill', 'shipped', T), ('wide-sixfill', 'nest-six', S), ('wide-two512', 'nest-twowide', S), ('wide-two1024', 'wide-two512', S), ('wide-three', 'nest-twowide', S), ('wide-three512', 'wide-two512', S), ('wide-three512', 'wide-three', S)): print('%s - %s  %+.2f [%+.2f, %+.2f]' % (a, b, *diff(a, b, s)))
