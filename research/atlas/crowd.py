"""crowd.py DENSE_LEAF_RESULTS   Does the crowding number, found on made-up games, hold on real seeds it has not seen?"""
import csv, glob, sys
import numpy as np
H = {r['seed']: np.array([int(c) for c in r['holes']]) for r in csv.DictReader(open('research/atlas/results/seed-holes.csv'))}
crowd = lambda x: int((abs(np.diff(x)) == 1).sum() + (x[2:] == x[:-2]).sum())
rng = np.random.default_rng(3)
def line(name, x, y):
    x, y = np.asarray(x, float), np.asarray(y, float); s = lambda i: np.polyfit(x[i], y[i], 1)[0]; c = lambda i: np.corrcoef(x[i], y[i])[0, 1]
    B = [(s(i), c(i)) for i in (rng.integers(0, len(x), len(x)) for _ in range(4000))]; lo, hi = np.percentile(B, (2.5, 97.5), axis=0)
    print('%-34s %4d seeds  slope %+.3f [%+.3f, %+.3f]  correlation %+.3f [%+.3f, %+.3f]  explains %.1f%%' % (name, len(x), s(slice(None)), lo[0], hi[0], c(slice(None)), lo[1], hi[1], 100 * c(slice(None)) ** 2))
F = list(csv.DictReader(open('research/atlas/results/fewest.csv')))
x = [crowd(H[r['seed']]) for r in F]; print('crowding of the 128 seeds: mean %.1f, sd %.1f' % (np.mean(x), np.std(x)))
for k in ('beam_240000', 'beam_6000', 'atlas_1000000', 'legal_neon115'): line(k, x, [int(r[k]) for r in F])
A = {}
for f in glob.glob(sys.argv[1] + '/*.csv'):
    arm = f.split('/')[-1].rsplit('-', 1)[0]
    for l in open(f):
        v = l.split(',')
        if v[0] in H: A.setdefault(arm, {})[v[0]] = int(v[1])
s = sorted(set.intersection(*(set(v) for v in A.values()))); x = np.array([crowd(H[i]) for i in s])
for a in sorted(A): line('legal ' + a, x, [A[a][i] for i in s])
Y = np.array([[A[a][i] for a in sorted(A)] for i in s]); line('legal, mean of the three', x, Y.mean(1))
order = np.argsort(x, kind='stable'); n = len(s)
for lo, hi in ((0, 10), (10, 50), (50, 90), (90, 100)):
    q = order[n * lo // 100:n * hi // 100]; print('legal, seeds %2d%% to %3d%% by crowding (%d to %d): mean %.2f, at most 175 in %.1f%%, at most 170 in %d of %d games' % (lo, hi, x[q].min(), x[q].max(), Y[q].mean(), 100 * (Y[q] <= 175).mean(), (Y[q] <= 170).sum(), Y[q].size))
