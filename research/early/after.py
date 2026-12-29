"""after.py FILE..     Looked at afterwards: is the gain of grade.py spread out? Halves of the jobs, without the best walks, and with the futures split in two (what one half of the futures says about the locks the other half likes)."""
import gzip, sys, numpy as np
sys.argv, files = sys.argv[:1], sys.argv[1:]
PACE = .535
def price(x, T): return -np.log(np.mean(np.exp(-T * (x - x.mean())))) / T + x.mean()
S, whole = {}, set()
for f in files:
    for l in gzip.open(f, 'rt'):
        if not l.endswith('\n'): continue
        v = l.rstrip('\n').split('\t'); w = (int(f.split('early-')[1].split('/')[0]), f, v[0])
        if v[1] == 'end': whole.add(w)
        else: S.setdefault(w, []).append(None if v[2] == '-' else [np.array(y.split(','), float) / 1000 for y in v[2].split(';')])
g = {w: 100 / PACE * sum(price(x[1], 1.35) - price(x[3], 1.35) for x in S[w] if x) / 60 for w in whole}; v = np.array(list(g.values()))
print(f'all {v.mean():+.3f}%, better than nothing in {(v > 0).mean():.0%} of the walks, median walk {np.median(v):+.3f}%'); print('jobs 0-6 %+.3f%%, jobs 7-13 %+.3f%%' % tuple(np.mean([y for w, y in g.items() if (w[0] < 7) == h]) for h in (True, False)))
print('without the best 8, 40 walks: %+.3f%%, %+.3f%%; without the worst 8, 40: %+.3f%%, %+.3f%%' % (np.sort(v)[:-8].mean(), np.sort(v)[:-40].mean(), np.sort(v)[8:].mean(), np.sort(v)[40:].mean()))
x = [x for w in whole for x in S[w] if x]; a, b = (np.array([price(y[1][k::2], 1.35) - price(y[3][k::2], 1.35) for y in x]) for k in (0, 1)); print(f'{len(x)} changed locks: {a.mean():+.3f} and {b.mean():+.3f} rows by even and odd futures, correlation {np.corrcoef(a, b)[0, 1]:.2f}; better by all futures in {np.mean([price(y[1], 1.35) > price(y[3], 1.35) for y in x]):.0%}')
