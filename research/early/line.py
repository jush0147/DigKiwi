"""line.py RESULTS     How long good games wait for the switch line of Luck (expected count at most 177, the fit in the console). RESULTS holds leave-trace-*/trace.csv.gz: ordinary play, replayed."""
import glob, gzip, sys, numpy as np
G = {}
for f in glob.glob(sys.argv[1] + '/leave-trace-*/trace.csv.gz'):
    for l in gzip.open(f, 'rt'): s, n, i, r, c = l.strip().split(','); G.setdefault(s, (int(n), []))[1].append((int(i), int(r), float(c)))
for lo, hi in ((0, 167), (168, 170), (171, 172), (173, 175)):
    o = []
    for n, x in G.values():
        if lo <= n <= hi: x = np.array(x); e = x[:, 0] - 8.370 + 1.8660 * x[:, 1] + 1.363 * x[:, 2]; k = np.flatnonzero(e <= 177); k = int(k[0]) if len(k) else len(x) - 1; o.append((k, x[k, 1], (e > 177)[: int(np.sum(x[:, 1] >= 18))].sum()))
    o = np.array(o); print(f'{lo}-{hi}: {len(o)} games, first at the line at lock {np.median(o[:, 0]):.0f} (quartiles {np.quantile(o[:, 0], .25):.0f}, {np.quantile(o[:, 0], .75):.0f}), {np.median(o[:, 1]):.0f} rows left; locks above the line with 18 rows or more left: {o[:, 2].mean():.0f}')
