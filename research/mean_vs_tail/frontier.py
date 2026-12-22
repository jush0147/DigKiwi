"""Summarise the exact laws. Usage: python3 frontier.py k1.csv [k2.csv ...]"""
import csv, math, sys
from statistics import NormalDist
for name in sys.argv[1:]:
    law = {}
    for r in csv.DictReader(open(name)):
        law.setdefault((r['policy'], r['beta']), []).append(float(r['cdf']))
    best = law.pop(('best', '')); ref = law[('stationary', '0')]
    print('\n' + name)
    stat = {}
    for (_, b), c in law.items():
        p = [y - x for x, y in zip(c, c[1:])]
        mu = sum((i + 1) * q for i, q in enumerate(p)); sd = math.sqrt(sum((i + 1 - mu) ** 2 * q for i, q in enumerate(p)))
        stat[b] = mu, sd
    mu, sd = stat['0']
    # thresholds at which the mean-optimal policy succeeds with roughly these odds
    ts = [max(i for i, c in enumerate(ref) if c <= 10 ** -e) for e in (1, 2, 3, 4, 5, 6, 7, 8)]
    print('beta mean sd | P(N<=T)/P0 at T =', ts)
    for (_, b), c in law.items():
        print(f'{b:>4} {stat[b][0]:8.3f} {stat[b][1]:6.3f} |', ' '.join(f'{c[t] / ref[t]:6.3f}' for t in ts))
    print('best possible      |', ' '.join(f'{best[t] / ref[t]:6.3f}' for t in ts))
    def shift(t):  # pieces by which the mean-optimal CDF must move left to equal the optimum
        u = t
        while ref[u] < best[t]: u += 1
        return u - 1 - t + math.log(best[t] / ref[u - 1]) / math.log(ref[u] / ref[u - 1])
    print('worth in pieces    |', ' '.join(f'{shift(t):6.3f}' for t in ts))
    print('P0                 |', ' '.join(f'{ref[t]:6.1e}' for t in ts))
    print('normal / exact     |', ' '.join(f'{NormalDist(mu, sd).cdf(t + .5) / ref[t]:6.2f}' for t in ts))
