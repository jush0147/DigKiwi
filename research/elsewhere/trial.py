"""trial.py BATCH_RESULTS   Pieces per 100 rows of players that try their locks out. Written before the data."""
import glob, sys, collections
import numpy as np
rng = np.random.default_rng(6)
D = collections.defaultdict(dict); early = collections.Counter()
for f in sorted(glob.glob(sys.argv[1] + '/trial-*/*.csv')):
    for l in open(f):
        v = l.strip().split(','); D[v[0], v[1]][int(v[3])] = [float(x) for x in v[4:]]
def rate(x, n=8000):
    I = rng.integers(0, len(x), (n, len(x))); b = x[I, 0].sum(1) / x[I, 1].sum(1) * 100
    return x[:, 0].sum() / x[:, 1].sum() * 100, b
say = lambda m, b: f'{m:.2f} [{np.percentile(b, 2.5):.2f}, {np.percentile(b, 97.5):.2f}]'
R = {}
for k in sorted(D):
    x = np.array(list(D[k].values())); m, b = R[k] = rate(x)
    print(f'{k[0]:7} {k[1]:7} {len(x):5} seeds {x[:, 0].sum():9.0f} locks: {say(m, b)} pieces per 100 rows, boxed in {x[:, 2].sum():.0f}, futures per lock {x[:, 3].sum() / x[:, 0].sum():.0f}, changed {100 * x[:, 4].sum() / x[:, 0].sum():.1f}%, {x[:, 5].sum() / x[:, 0].sum():.2f} s per lock')
for k in R:
    if k[1][0] == '0': continue
    for o in R:
        if o[1][0] != '0': continue
        (m, b), (m0, b0) = R[k], R[o]
        print(f'{k[0]} {k[1]} less than plain {o[0]}: {say(m0 - m, b0 - b)}, dug {say(100 * (m0 / m - 1), 100 * (b0 / b - 1))}% faster')
