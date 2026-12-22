"""Not registered: what the priced switches say about the headroom of #96. Usage: python3 after.py DIR"""
import glob, sys
import numpy as np
rng = np.random.default_rng(0)
boards, ends = {}, {}
for w in ('wide', 'own'):
    for f in sorted(glob.glob(f'{sys.argv[1]}/{w}-*.csv')):
        for l in open(f):
            r = l.strip().split(',')
            if r[1] == 'end':
                ends[w, r[0]] = [int(x) for x in r[2:]]
            else:
                boards.setdefault((w, r[0]), []).append([float(x) for x in r[2:]])
def ci(v):
    return f'{v[0]:+.4f} [{np.percentile(v[1:], 2.5):+.4f}, {np.percentile(v[1:], 97.5):+.4f}]'
for w in ('wide', 'own'):
    k = [s for a, s in ends if a == w]
    e = np.array([ends[w, s] for s in k], float)
    x = [np.array(boards.get((w, s), np.empty((0, 8)))) for s in k]
    d = np.r_[[np.arange(len(k))], rng.integers(len(k), size=(10000, len(k)))]
    pace = e[d, 2].sum(1) / e[d, 1].sum(1)
    print(f'boards of {w}: gain of one switch per lock, as a share of the pace')
    for name, c in (('narrow plays on, 10 locks', 2), ('V2 Wide plays on, 40 locks', 7)):
        s = np.array([a[:, c].sum() for a in x])
        print(f'  {name:28s}', ci(100 * s[d].sum(1) / e[d, 0].sum(1) / pace), '%')
    a = np.vstack(x)
    owner = np.repeat(np.arange(len(k)), [len(v) for v in x])
    print('  correlation over switches of the gain with either player on', f'{np.corrcoef(a[:, 4], a[:, 7])[0, 1]:.2f}', '(both noisy)')
    def cut(name, m):
        n = np.bincount(owner[m], minlength=len(k)); s = np.bincount(owner[m], a[m, 7], len(k)); z = np.bincount(owner[m], a[m, 2], len(k))
        print(f'  {name:28s} {m.sum():5d} switches, narrow 10', ci(z[d].sum(1) / n[d].sum(1)), ' V2 Wide 40', ci(s[d].sum(1) / n[d].sum(1)))
    q = np.quantile(a[:, 1], [0, .25, .5, .75, 1])
    for i in range(4):
        cut(f'hoped {q[i]:.2f} to {q[i + 1]:.2f}', (a[:, 1] >= q[i]) & ((a[:, 1] < q[i + 1]) | (i == 3)))
    for r in range(1, 5):
        cut(f'V2 Wide ranked it {r + 1}', a[:, 0] == r)
