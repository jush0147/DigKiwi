"""teach.py RESULTS   Reads the rates of the six networks as PLAN.md says: a stronger teacher, then averaging."""
import sys, glob, re
import numpy as np
from math import sqrt
from collections import defaultdict
try: from scipy.stats import t as student; q = lambda f: student.ppf(.975, f)
except ImportError:  # Cornish-Fisher around the normal quantile, good to a percent from three degrees of freedom on
    z = 1.959964; q = lambda f: z + (z**3 + z) / (4 * f) + (5 * z**5 + 16 * z**3 + 3 * z) / (96 * f**2) + (3 * z**7 + 19 * z**5 + 17 * z**3 - 15 * z) / (384 * f**3)
R = defaultdict(list)
for f in sorted(glob.glob(sys.argv[1] + '/teach-*/rates.txt')):
    for l in open(f):
        m = re.match(r'small\.bin\+(\S+) width (\d+) chance (\d+) .*pieces/100 (\S+) se (\S+) resets (\d+)', l)
        if m: R[m[1], int(m[2])].append((float(m[4]), float(m[5]), int(m[6])))
def one(k):  # runs of the same network: weights by their size, which is equal here
    v = np.array(R[k]); return v[:, 0].mean(), sqrt((v[:, 1]**2).sum()) / len(v)
name = lambda g, k: f'n{g}-{k}.bin'; three = lambda g: ','.join(name(g, k) for k in (1, 2, 3)); six = three(16) + ',' + three(64); both = six + ',' + ','.join('~' + x for x in six.split(','))
for k in sorted(R, key=lambda k: (k[1], len(k[0]), k[0])): print(k[1], k[0].replace('.bin', ''), '%.2f +- %.2f' % one(k), len(R[k]), 'runs, boxed', sum(x[2] for x in R[k]))
for w in (256, 16):
    try: G = {g: np.array([one((name(g, k), w)) for k in (1, 2, 3)]) for g in (16, 64)}
    except IndexError: print('width', w, 'not complete'); continue
    a, b = G[64][:, 0], G[16][:, 0]; va, vb = a.var(ddof=1) / 3, b.var(ddof=1) / 3; s = sqrt(va + vb); f = (va + vb)**2 / (va**2 / 2 + vb**2 / 2); d = a.mean() - b.mean()
    print(f'width {w}: teacher 64 minus teacher 16 {d:+.2f} [{d - q(f) * s:+.2f}, {d + q(f) * s:+.2f}] by the starts; error of the games alone {sqrt((G[16][:, 1]**2).sum() + (G[64][:, 1]**2).sum()) / 3:.2f}')
    D = []
    for g in (16, 64):
        if (three(g), w) in R:
            m, e = one((three(g), w)); d = m - G[g][:, 0].mean(); D.append((d, sqrt(e**2 + (G[g][:, 1]**2).sum() / 9))); print(f'   three of teacher {g} on average minus the three alone {d:+.2f} +- {D[-1][1]:.2f}')
    if len(D) == 2: d, e = np.mean([x[0] for x in D]), sqrt(D[0][1]**2 + D[1][1]**2) / 2; print(f'   both together {d:+.2f} [{d - 1.96 * e:+.2f}, {d + 1.96 * e:+.2f}]')
    for k, t in ((six, 'six'), (both, 'six and their mirrors')):
        if (k, w) in R: m, e = one((k, w)); al = np.concatenate([G[16], G[64]]); d, e = m - al[:, 0].mean(), sqrt(e**2 + (al[:, 1]**2).sum() / 36); print(f'   {t} minus the six alone {d:+.2f} [{d - 1.96 * e:+.2f}, {d + 1.96 * e:+.2f}]')
