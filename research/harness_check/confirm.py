"""confirm.py     The 64 starts registered for the confirmation of #260, both players through the shipped engine; then with the 48 starts that picked the player."""
import csv, numpy as np
def read(f):
    R = {}
    for a, s, n, t in csv.reader(open('research/harness_check/' + f)): R.setdefault(a, {})[int(s)] = int(n), int(t)
    return R
def show(t, d): b = d[np.random.default_rng(1).integers(0, len(d), (20000, len(d)))].mean(1); print(f'{t}: {len(d)} pairs, fun192_w72 minus base {d.mean():+.2f} [{np.percentile(b, 2.5):+.2f}, {np.percentile(b, 97.5):+.2f}], fewer/same/more {(d < 0).sum()}/{(d == 0).sum()}/{(d > 0).sum()}')
A, B = read('shipped-64.csv'), read('shipped.csv'); f = lambda R: np.array([R['fun192_w72'][s][0] - R['base'][s][0] for s in sorted(R['base'])])
for a in A: v = np.array(list(A[a].values())); print(f'{a}: mean {v[:, 0].mean():.2f}, sd {v[:, 0].std(ddof=1):.2f}, topped out {v[:, 1].sum()}')
show('the 64 registered starts', f(A)); show('the 48 that picked it', f(B)); show('all', np.r_[f(A), f(B)])
