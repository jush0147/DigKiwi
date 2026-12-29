"""again.py DIR THREE     Neon's 32 whole games of #341 (blind_full_*.csv in DIR) read again: how much hangs on the one best game of `shipped`, and against the long run of V2 Wide 48 Net
(the 6,048 openings of research/select_check/three.csv.gz). The luck the four players share on the same openings is taken off with the known mean of the long run (control variate)."""
import csv, glob, gzip, sys, numpy as np
R = {}
for f in sorted(glob.glob(sys.argv[1] + '/blind_full_*.csv')):
    for r in csv.DictReader(open(f)): R.setdefault(r['seed'], {})[r['arm']] = int(r['locks'])
arms = ['shipped', 'clean_cap', 'greedy_dig', 'lse_167']; X = np.array([[v[a] for a in arms] for v in R.values() if all(a in v for a in arms)], float); n = len(X); rng = np.random.default_rng(1)
P = np.array([float(x['net']) for x in csv.DictReader(gzip.open(sys.argv[2], 'rt'))]); W = P[rng.integers(0, len(P), (20000, n))]; tail = lambda x, a=0: -np.log(np.exp(-.4 * (x - 183)).mean(a)) / .4
print(f'{n} openings; V2 Wide 48 Net over {len(P)} openings: mean {P.mean():.2f}, sd {P.std():.2f}')
for k, a in enumerate(arms):
    z = X[:, k]; print(f'{a}: mean {z.mean():.2f}, sd {z.std(ddof=1):.2f}, tail(.40) {tail(z):+.2f}; share of {n}-game samples of the long run at or below: mean {(W.mean(1) <= z.mean()).mean():.3f}, sd {(W.std(1, ddof=1) <= z.std(ddof=1)).mean():.3f}, tail {(tail(W, 1) <= tail(z)).mean():.3f}')
    if k:
        b = np.cov(z, X[:, 0])[0, 1] / X[:, 0].var(ddof=1); e = (z - b * X[:, 0]).std(ddof=2) / n ** .5; m = z.mean() - b * (X[:, 0].mean() - P.mean()) - P.mean(); print(f'    against the long run, shared luck off: mean {m:+.2f} [{m - 2.04 * e:+.2f}, {m + 2.04 * e:+.2f}]')
        Y = X[np.argsort(X[:, 0])[1:]]; print(f'    tail against shipped {tail(X[:, k]) - tail(X[:, 0]):+.2f}; without the best game of shipped ({X[:, 0].min():.0f}) {tail(Y[:, k]) - tail(Y[:, 0]):+.2f}')
