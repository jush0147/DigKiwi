"""direct_after.py games.csv.gz FILE.jsonl..     After the fact: do the three players differ among the good games? Same openings, so only the pairs that disagree say anything."""
import sys, csv, gzip, json, numpy as np
from math import comb
S = {r['seed']: r for r in csv.DictReader(gzip.open(sys.argv[1], 'rt'))}; G = {r['seed']: r['pieces'] for f in sys.argv[2:] for r in map(json.loads, open(f))}; K = list(S); g = np.random.default_rng(1); n = len(K); pick = [g.integers(0, n, n) for _ in range(5000)]
net = np.array([G[s] for s in K]); P = {'fun_base': np.array([int(S[s]['base_locks']) for s in K]), 'sel_v2': np.array([int(S[s]['sel_locks']) for s in K])}
for name, x in P.items():
    for t in (170, 175, 180):
        a, b = int(((x <= t) & (net > t)).sum()), int(((x > t) & (net <= t)).sum()); m = a + b; p = min(1, 2 * sum(comb(m, i) for i in range(min(a, b) + 1)) / 2 ** m); print(f'{name} <={t}: only it {a}, only the installed player {b}, both {int(((x <= t) & (net <= t)).sum())}; two-sided {p:.2f}')
    for t in (.25, .5):
        u, v = np.exp(-t * (x - 183)), np.exp(-t * (net - 183)); q = [u[i].mean() / v[i].mean() for i in pick]; print(f'{name} games weighed by exp(-{t} a piece): {u.mean() / v.mean():.2f} times [{np.percentile(q, 2.5):.2f}, {np.percentile(q, 97.5):.2f}]')
