"""How far above the true limit does a judge as blind as ours land? Read off three small games whose
limit is known, and carried over to the real game. Usage: calibrate.py SMALL_FOLDER"""
import sys, numpy as np
G = {}
for g in ('iIVO', 'IVTO', 'VOJL'):
    L = [l.strip() for l in open(f'{sys.argv[1]}/c-{g}.txt')]
    e = [float(x) for x in L[2].split('[')[1].split(']')[0].split(',')]
    pick = [i for i in range(len(e)) if e[i] > 93 and e.index(e[i]) == i]
    rows = [l.split(',') for l in L[3:]]
    G[g] = [(r[0] + r[1], float(r[8]), [100.] + [e[i] for i in pick], [float(r[5])] + [float(r[10 + i]) for i in pick]) for r in rows
            if float(r[3]) > 0]
# Real game: blindness and penalized pieces of each judge, at width 180 and at infinite width (section 25).
REAL = {'a2 1': (.594, 165.59, 164.9), 'a2 2': (.547, 168.20, 166.8), 'a2 3': (.474, 169.59, 166.7), 'big 1': (.531, 168.22, 166.7), 'big 2': (.482, 170.03, 169.2)}


def bias(g, u, eff):
    """Bias in percent of the judges whose blindness on the path of a player of this strength is u: a local line."""
    x = np.array([np.interp(eff, r[2][::-1], r[3][::-1]) for r in G[g]]); y = np.array([r[1] for r in G[g]])
    w = np.exp(-((x - u) / .05)**2 / 2)
    if u < x.min() - .01:
        return float(y[x.argmin()])
    s, c = np.polyfit(x, y, 1, w=np.sqrt(w))
    return s * u + c


print('bias in percent, then the limit in pieces it implies')
for eff in (88, 90, 91, 92, 93, 94, 95, 96):
    print(f'the player of the blindness test makes {eff}% of the best pace')
    out = {1: [], 2: []}
    for n, (u, *d) in REAL.items():
        b = [bias(g, u, eff) for g in G]
        ends = [[x * (1 + i / 100) for i in b] for x in d]
        out[1].append(ends[0]); out[2].append(ends[1])
        print(f'  {n:6} u {u:.3f}  bias', ' '.join(f'{i:5.1f}' for i in b), ' | width 180', ' '.join(f'{i:.1f}' for i in ends[0]), ' | infinite', ' '.join(f'{i:.1f}' for i in ends[1]))
    for k, name in ((1, 'width 180'), (2, 'infinite width')):
        x = np.array(out[k]); print(f'  {name}: by game', np.round(x.mean(0), 1), 'by judge', np.round(x.mean(1), 1), f'all {x.mean():.1f}, from {x.min():.1f} to {x.max():.1f}')
