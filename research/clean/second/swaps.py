"""swaps.py BLIND SAID..   #194 from its game file, and what V2 Wide said before the 43 swapped locks against what happened."""
import csv, sys, numpy as np
R = list(csv.DictReader(open(sys.argv[1] + '/games.csv'))); G = {r['i']: r for r in R}; rng = np.random.default_rng(1); I = rng.integers(0, len(R), (20000, len(R)))
for n, x in (('pieces', [int(r['sub']) - int(r['wide']) for r in R]), ('rows by lock 12', [int(r['d12']) for r in R])): x = np.array(x); print(n, len(x), f'{x.mean():+.3f} [{np.percentile(x[I].mean(1), 2.5):+.3f}, {np.percentile(x[I].mean(1), 97.5):+.3f}]')
for f in sys.argv[2:]:
    Q = [l.strip().split(',') for l in open(f)]; bad = lambda v: v in ('', 'NaN'); gap = np.array([np.nan if bad(r[1]) or bad(r[2]) else float(r[2]) - float(r[1]) for r in Q])
    d = np.array([-int(G[r[0]]['d12']) for r in Q]); p = np.array([int(G[r[0]]['sub']) - int(G[r[0]]['wide']) for r in Q]); print(f.split('/')[-1], len(Q), 'swaps, its own lock is the best it knows in', sum(r[1] == r[3] and not bad(r[1]) for r in Q))
    for n, k in (('dropped early, no score', np.isnan(gap)), ('worse by .7 or more', gap >= .7), ('.3 to .7', (gap < .7) & (gap >= .3)), ('less than .3', gap < .3)):
        if not k.sum(): continue
        ci = lambda x: '%+.2f [%+.2f, %+.2f]' % (x[k].mean(), *np.percentile(x[k][rng.integers(0, k.sum(), (10000, k.sum()))].mean(1), [2.5, 97.5])); print(f'  {n:26} {k.sum():3} lost {ci(d)} rows in 12 locks, {ci(p)} pieces')
