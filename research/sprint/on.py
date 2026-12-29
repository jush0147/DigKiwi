"""on.py PRICED ON..     The price checked by play: rows dug after nine locks and 24 more by V2 Wide 48 Net from both boards (on.mjs; the worlds where the two boards differ), against what the prices said for the same worlds."""
import sys, numpy as np
W = {}
for l in open(sys.argv[1]): v = l.rstrip('\n').split('\t'); W.setdefault(int(v[0]), {})[v[1]] = (int(v[4]), np.mean([float(x) for x in v[7].split(',')]) / 1000)
X = np.array([[float(x) for x in l.split()] for f in sys.argv[2:] for l in open(f)]); r = np.random.default_rng(1).integers(0, len(X), (10000, len(X)))
real = X[:, 1] - X[:, 2]; said = np.array([(lambda a, b: a[0] - a[1] - b[0] + b[1])(W[int(w)]['astra'], W[int(w)]['wide']) for w in X[:, 0]]); early = np.array([W[int(w)]['astra'][0] - W[int(w)]['wide'][0] for w in X[:, 0]])
def say(n, d): print(f'{n}: {d.mean():+.3f} [{np.percentile(d[r].mean(1), 2.5):+.3f}, {np.percentile(d[r].mean(1), 97.5):+.3f}] rows')
print(len(X), 'of', len(W), 'worlds'); say('after nine locks, astra minus wide', early); say('after 33 locks, by play', real); say('the total the prices gave', said); say('play minus prices', real - said); print('astra ahead', (real > 0).sum(), 'level', (real == 0).sum(), 'behind', (real < 0).sum())
