"""Whole games, early stopping minus the usual player, on the seeds of #113.
python3 decide.py SEEDS LUCK_DIR PUBLISHED_DIR   Prints every stop and the state at the last game."""
import glob, os, sys
import numpy as np
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sequential_run.py')).read()
ALPHA, START, MARGIN = .05, 50, .63
row = lambda l: (lambda q: (q[0], [float(v) for v in q[1:]]))(l.strip().split(','))
old = dict(row(l) for f in glob.glob(sys.argv[3] + '/dense-*.csv') for l in open(f))
new = {}
for s in (l.strip() for l in open(sys.argv[1])):  # an unbroken run from the first seed, so that no long game is left out
    try: k, v = row(open(f'{sys.argv[2]}/{s}').read())
    except OSError: break
    new[k] = v
N = len(new); T = np.arange(1, N + 1)
exec(src[src.index('def radius'):src.index('RAD =')]); exec(src[src.index('def live'):src.index('def stop')])
a, b = np.array(list(new.values())), np.array([old[k] for k in new])
assert max(a[:, 0].max(), b[:, 0].max()) < 999
luck = lambda x: np.c_[x[:, 3::2].sum(1), x[:, 4::2].sum(1)]
print(N, 'games; mean', a[:, 0].mean().round(2), 'usual', b[:, 0].mean().round(2)); rad = radius(300)
for name, (m, sd) in {'luck removed': live(a[:, 0], b[:, 0], luck(a), luck(b)), 'raw': live(a[:, 0], b[:, 0], luck(a) * 0, luck(b) * 0)}.items():
    lo, hi = m - sd * rad, m + sd * rad; w = 1.96 * sd[-1] / N**.5
    print(f'{name:12s} gap {m[-1]:+.3f}, sd {sd[-1]:.2f}, sequence [{lo[-1]:+.3f}, {hi[-1]:+.3f}], ordinary 95% [{m[-1]-w:+.3f}, {m[-1]+w:+.3f}]')
    for what, hit in (('stronger', hi < 0), ('weaker', lo > 0), ('keeps some of the gain', hi < MARGIN)):
        i = np.flatnonzero(hit[START - 1:])
        if len(i): print(f'   {what}: first at game {i[0] + START}')
