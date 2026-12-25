"""Reads the check of AGAIN.md. Usage: again.py research/beam_loss"""
import glob, gzip, sys, numpy as np
D = sys.argv[1]; rng = np.random.default_rng(0); first, new = {}, {0: {}, 1: {}}
for f in glob.glob(D + '/results/*.gz'):
    for l in gzip.open(f, 'rt'):
        x = l.strip().split(',')
        if x[0] == 'S' and x[9] != '-': first[x[1], x[2]] = ((float(x[9]) + float(x[11])) / 512, x[5])
for f in glob.glob(D + '/again/*.csv'):
    for l in open(f):
        x = l.strip().split(',')
        if x[0] != 'E': assert first[x[0], x[1]][1] == x[2]; new[int(x[3])][x[0], x[1]] = float(x[4])
ks = sorted(first); a = np.array([first[k][0] for k in ks])
def ci(v): m = v[rng.integers(0, len(v), (10000, len(v)))].mean(1); return '%+.3f [%+.3f, %+.3f] rows, %+.2f [%+.2f, %+.2f] pieces a game' % (v.mean(), *np.percentile(m, [2.5, 97.5]), *(-184 / .54 * 97 / 2400 * x for x in (v.mean(), *np.percentile(m, [97.5, 2.5]))))
print('first run, narrow width 16:', ci(a))
for who, name in ((0, 'narrow width 64'), (1, 'the stock player')):
    v = np.array([new[who][k] for k in ks]); print(f'{name}: {len(v)} boards', ci(v), f'; correlation with the first run {np.corrcoef(a, v)[0, 1]:.2f}')
