"""grade_wide.py main.csv WORDS     As grade.py, for the player with the trials and without the narrowing. Percent of the pace over all boards, 95% by whole walks. See PLAN.md."""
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
for a, b in [('sel_wide', 'shipped'), ('sel_v2', 'shipped'), ('base', 'shipped'), ('sel_wide', 'sel_v2')]: against(a, b)
t = lambda n: np.array([F[b]['t' + n][0] for b in F]); print('time against shipped (median of the ratios, one thread, the same run):', f"sel_wide {100 * (np.median(t('sel_wide') / t('shipped')) - 1):+.1f}%, mean {t('sel_wide').mean():.0f} against {t('shipped').mean():.0f} ms")
