"""Scores of real games with the luck of every reveal taken out. Usage: python3 fair.py GAMES_G3.csv.gz GAMES_G4.csv.gz"""
import csv, gzip, sys
import numpy as np
rng = np.random.default_rng(0)
known = {}
for f in sys.argv[1:]:
    for r in csv.DictReader(gzip.open(f, 'rt')):
        known[r['seed'], r['strategy']] = (r['status'], int(r['pieces']))
data, wrong = {}, 0
for s in ('kite', 'flux', 'wide', 'wide_v2', 'convert'):
    d = {}
    for l in open(f'results/fair/{s}.csv'):
        r = l.strip().split(',')
        status, n = known[r[0], s]
        wrong += (int(r[2]) != n) if status == 'finish' else (int(r[2]) != 999)
        if r[2] != '999':
            d[r[0]] = [float(x) for x in r[2:3] + r[4:]]
    data[s] = d
print(f'{sum(map(len, data.values()))} finished games, {wrong} differ from the published record')
split = lambda x: np.c_[x[:, 1::2].sum(1), x[:, 2::2].sum(1)]


def share(v, w):
    n = len(v)
    b = [np.var(w[i]) / np.var(v[i]) for i in rng.integers(n, size=(4000, n))]
    return f'{np.var(w) / np.var(v):.1%} [{np.percentile(b, 2.5):.1%}, {np.percentile(b, 97.5):.1%}]'


# Two coefficients for the whole team of players, always from the other half of the seeds.
order = {s: {k: i % 2 for i, k in enumerate(d)} for s, d in data.items()}
def fit(h):
    X, y = [], []
    for s, d in data.items():
        x = np.array([v for k, v in d.items() if order[s][k] != h])
        z = split(x)
        X.append(z - z.mean(0)); y.append(x[:, 0] - x[:, 0].mean())
    return np.linalg.lstsq(np.vstack(X), np.hstack(y), rcond=None)[0]
W = [fit(0), fit(1)]
print('pieces per row of luck, from each half:', [w.round(2).tolist() for w in W])
fair = {s: {k: v[0] - split(np.array([v]))[0] @ W[order[s][k]] for k, v in d.items()} for s, d in data.items()}
print('variance left after taking the luck out:')
for s, d in data.items():
    x = np.array(list(d.values())); n, a = x[:, 0], np.array(list(fair[s].values())); z = split(x)
    e = z.std(0) / len(z) ** .5
    print(f'  {s:8s} {len(n)} games, mean {n.mean():.2f} -> {a.mean():.2f}, sd {n.std(ddof=1):.2f} -> {a.std(ddof=1):.2f}, left {share(n, a)}; mean luck pieces {z[:, 0].mean():+.3f} (se {e[0]:.3f}), garbage {z[:, 1].mean():+.3f} (se {e[1]:.3f})')
print('paired differences:')
for a, b in (('wide', 'kite'), ('wide', 'flux'), ('kite', 'flux'), ('wide_v2', 'convert')):
    k = [x for x in data[a] if x in data[b]]
    u = np.array([data[a][x][0] - data[b][x][0] for x in k]); v = np.array([fair[a][x] - fair[b][x] for x in k])
    full = [known[x, a][1] - known[x, b][1] for x in {s for s, _ in known} if known.get((x, a), ('',))[0] == 'finish' == known.get((x, b), ('',))[0]]
    print(f'  {a} - {b}: raw {u.mean():+.2f} se {u.std() / len(u) ** .5:.2f}, fair {v.mean():+.2f} se {v.std() / len(v) ** .5:.2f}, variance left {share(u, v)}, all {len(full)} seeds {np.mean(full):+.2f} se {np.std(full) / len(full) ** .5:.2f}')
