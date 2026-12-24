"""fair.py BATCH_RESULTS DENSE_LEAF_RESULTS   Does it help not to peek while imagining? 384 seeds, public knowledge only."""
import glob, sys
import numpy as np
S = [l.strip() for l in open('research/atlas/seeds-nest.txt')]
def read(pattern):
    d = {}
    for f in glob.glob(pattern):
        for l in open(f): v = l.split(','); d[v[0]] = (int(v[1]), v[2])
    assert all(s in d for s in S), pattern; return np.array([d[s][0] for s in S], float), d
G = {}; T = {}
for n in ('one', 'two', 'twowide', 'twofair', 'six', 'sixfair'):
    g, d = read('%s/glimpse-nest-%s*/games.csv' % (sys.argv[1], n) if n not in ('two', 'six') else '%s/glimpse-nest-%s/games.csv' % (sys.argv[1], n)); G[n] = g; T[n] = np.mean([float(d[s][1]) for s in S])
for n in ('narrow', 'dense'): G[n] = read('%s/%s-*.csv' % (sys.argv[2], n))[0]
rng = np.random.default_rng(5); I = rng.integers(0, len(S), (4000, len(S)))
for n, y in G.items(): print('%-8s mean %.2f sd %.2f best %d <=175 %d <=170 %d died %d  cpu %.0f s' % (n, y.mean(), y.std(ddof=1), y.min(), (y <= 175).sum(), (y <= 170).sum(), (y == 999).sum(), T.get(n, 0)))
for a, b, w in (('twofair', 'twowide', 'main'), ('sixfair', 'six', 'second'), ('sixfair', 'dense', 'third'), ('twofair', 'one', 'also'), ('two', 'one', 'also'), ('twowide', 'two', 'also'), ('six', 'dense', 'also'), ('twofair', 'dense', 'also')):
    x = G[a] - G[b]; lo, hi = np.percentile(x[I].mean(1), (2.5, 97.5)); print('%-6s %s - %s  %+.2f [%+.2f, %+.2f]  %s' % (w, a, b, x.mean(), lo, hi, 'fewer' if hi < 0 else 'more' if lo > 0 else 'not visible'))
