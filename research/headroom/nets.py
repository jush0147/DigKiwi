"""nets.py DIR   The same search that never sees ahead (h1024:2:256) with four nets at its end, graded on the measured boards.
DIR: main.csv many.tsv honest.tsv (small table and shipped dense net) and n.d/{small,first,deep}.tsv."""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import words as w, hidden as h
S = sys.argv[1].rstrip('/') + '/'; H = 'h1024:2:256'; B = h.measured(S + 'main.csv'); keys = list(B); pos = {k: i for i, k in enumerate(keys)}
at, k, R = w.weigh([b[0] for b in keys]); F = {'small table alone': 'n.d/small.tsv', 'with 1024 256 64': 'n.d/first.tsv', 'with the shipped net': 'honest.tsv', 'with 2048 .. 8 layers': 'n.d/deep.tsv'}
G, E = {}, {}
for name, f in F.items():
    g = np.zeros(len(keys)); e = []
    for b, x in w.words([S + f]).items():
        said, c = B[b]; q = np.where(np.isfinite(x[H]) & (np.array(x[H]) < 12), x[H], np.inf)
        if not np.isfinite(q).any(): continue
        j = int(np.argmin(q)); m = min(len(c[0]), len(c[j])); g[pos[b]] = (c[0][:m] - c[j][:m]).mean()
        for j in range(1, len(c)):
            if np.isfinite(q[0]) and np.isfinite(q[j]) and said[j] <= .3: d = c[j] - c[0][:len(c[j])]; e.append(((q[j] - q[0] - d.mean()) ** 2 - d.var(ddof=1) / len(d), b[0]))
    G[name] = g; E[name] = np.array([z[0] for z in e])
def show(n, g): v = np.array(w.ratio(g, np.ones(len(keys)), at, k, R)) * 100 / w.PACE; return f'{n:34} {v[0]:+.2f}% [{v[1]:+.2f}, {v[2]:+.2f}]'
print('picks by the honest search, against the first lock of V2 Wide')
for n in F: print(' ', show(n, G[n]), f'  error of a gap, noise taken off: {max(0, E[n].mean()) ** .5:.4f} rows over {len(E[n])} locks')
print('against the shipped net')
for n in F:
    if n != 'with the shipped net': print(' ', show(n, G[n] - G['with the shipped net']))
