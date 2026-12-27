"""compare.py     The 48 starts of #260 again through the shipped engine (`engine`) against the published games. Run in the repository."""
import csv, numpy as np
D = 'research/'; N = {int(v[1]): v for v in list(csv.reader(open(D + 'funnel_reinvest/blind_48_all.csv')))[2:]}; R = {}
for a, s, n, t in csv.reader(open(D + 'harness_check/shipped.csv')): R.setdefault(a, {})[int(s)] = int(n), int(t)
for a, c in (('base', 2), ('fun192_w72', 14)):
    x = np.array([(R[a][s][0], int(N[s][c]), R[a][s][1], int(N[s][c + 5])) for s in N])
    for t, i in (('shipped engine', 0), ('published', 1)): print(f'{a:10} {t:14} {len(x)} games, mean {x[:, i].mean():.2f}, sd {x[:, i].std(ddof=1):.2f}, topped out {x[:, i + 2].sum()}')
    print(f'{"":10} same count in {(x[:, 0] == x[:, 1]).sum()}, published took more in {(x[:, 1] > x[:, 0]).sum()}, fewer in {(x[:, 1] < x[:, 0]).sum()}')
d = np.array([R['fun192_w72'][s][0] - R['base'][s][0] for s in N]); b = d[np.random.default_rng(1).integers(0, len(d), (20000, len(d)))].mean(1)
print(f'fun192_w72 minus base through the shipped engine: {d.mean():+.2f} [{np.percentile(b, 2.5):+.2f}, {np.percentile(b, 97.5):+.2f}], fewer/same/more {(d < 0).sum()}/{(d == 0).sum()}/{(d > 0).sum()}')
