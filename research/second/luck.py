"""luck.py SIGHT     SIGHT: `second_sight` with trials (`cheap:4`, `usual:4` ..) and looks. Within a lock, over its futures: how noisy is the gap of a trial to V2 Wide's own lock,
with the luck of the reveals left in (share 0), taken off (share 1) or in part, and with the gap of a small search that sees the whole future taken off as well."""
import sys, numpy as np
R = [{tuple(y.split('=')[0].rsplit(':', 1)): np.array(y.split('=')[1].split(','), float) for y in l.rstrip('\n').split('\t')[2:]} for l in open(sys.argv[1])]
names = list(dict.fromkeys(k for k, _ in R[0])); trials = [n[:-4] for n in names if n.endswith(':off')]; looks = [n for n in names if not n.endswith((':off', ':in'))]
gap = lambda n: np.array([r[n, j] - r[n, '0'] for r in R for k, j in r if k == n and j != '0'])
res = lambda x: (x - x.mean(1, keepdims=True)).ravel()
Z = [res(gap(n)) for n in looks]; word = gap(names[0]).shape
for t in trials:
    off, raw = gap(t + ':off'), gap(t + ':in'); L = res(off - raw); y = res(raw); n = off.shape[1]; sd = lambda v: (v @ v / (len(v) * (n - 1) / n)) ** .5
    b = -(y @ L) / (L @ L); print(f'{t}: {len(off)} locks, sd of one trial: luck left in {sd(y):.3f}, taken off {sd(res(off)):.3f}, best share {b:.2f}: {sd(y + b * L):.3f}')
    for s in (.5, .6, .7, .8, .9): print(f'   share {s}: {sd(y + s * L):.3f}', end='')
    print()
    for k, z in zip(looks, Z): print(f'   with {k}: r with the luck left in {np.corrcoef(y, z)[0, 1]:+.3f}, taken off {np.corrcoef(res(off), z)[0, 1]:+.3f}')
    X = np.stack([L] + Z, 1); c = np.linalg.lstsq(X, -y, rcond=None)[0]; print(f'   luck and all looks together: {sd(y + X @ c):.3f}, shares', np.round(c, 2), f'; worth {(sd(res(off)) / sd(y + X @ c)) ** 2:.2f} times the trials of today')
