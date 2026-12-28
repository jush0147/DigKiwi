"""grade.py main.csv WORDS     What Neon's players of #284 save on the measured boards, each against `base`, in the 48 futures no player saw. Percent of the pace over all boards, 95% by whole walks. See PLAN.md."""
import sys, os, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'headroom')); import words as w
B, F = w.measured(sys.argv[1]), w.words([sys.argv[2]]); keys = [b for b in B if len(B[b][0]) < 2 or b in F]; at, k, R = w.weigh([b[0] for b in keys]); names = [n for n in next(iter(F.values())) if n[0] != 't']
pick = lambda b, n: 0 if b not in F else -1 if np.isnan(F[b][n][0]) else int(np.argmin(F[b][n]))
P = {n: [pick(b, n) for b in keys] for n in names}; print(f'{len(keys)} boards, {len(F)} with a choice; not measured: ' + ', '.join(f'{n} {sum(p < 0 for p in P[n])}' for n in names))
def against(a, b):
    g = np.zeros(len(keys)); c = 0; ok = np.ones(len(keys))
    for i, q in enumerate(keys):
        x, y = P[a][i], P[b][i]
        if x < 0 or y < 0: ok[i] = 0; continue
        if x != y: c += 1; u, v = B[q][1][y], B[q][1][x]; m = min(len(u), len(v)); g[i] = (u[:m] - v[:m]).mean()
    v = np.array(w.ratio(g, ok, at, k, R)) * 100 / w.PACE; pc = w.RATE * (1 - 1 / (1 + v / 100)); z = g[g != 0]
    print(f'{a:8} against {b:8} another lock on {c:4} boards ({100 * c / ok.sum():4.1f}%), saves {v[0]:+.2f}% [{v[1]:+.2f}, {v[2]:+.2f}], a game {-pc[0]:+.2f} pieces [{-pc[2]:+.2f}, {-pc[1]:+.2f}]; better on {(z > 0).sum()}, worse on {(z < 0).sum()}')
for a, b in [('sel_v2', 'base')]: against(a, b)
t = lambda n: np.array([F[b]['t' + n][0] for b in F]); print('time against base (median of the ratios):', ', '.join(f'{n} {100 * (np.median(t(n) / t("base")) - 1):+.1f}%' for n in names))
# After the registered number: where the trials change a lock, how far apart V2 Wide 48 Net had the two.
d = [(B[q][0][P['sel_v2'][i]] - B[q][0][P['base'][i]], (lambda u, v: (u[:min(len(u), len(v))] - v[:min(len(u), len(v))]).mean())(B[q][1][P['base'][i]], B[q][1][P['sel_v2'][i]])) for i, q in enumerate(keys) if P['sel_v2'][i] != P['base'][i]]; d = np.array(d)
for lo, hi in ((-1, .05), (.05, .1), (.1, .3)): m = (d[:, 0] >= lo) & (d[:, 0] < hi); print(f'  said {lo} to {hi} rows dearer: {m.sum()} boards, saves {d[m, 1].mean():+.3f} rows each (+-{d[m, 1].std() / max(m.sum(), 1) ** .5:.3f})')
