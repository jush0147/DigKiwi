"""final_cut.py DIR FILE..    Neon's #245 on the measured boards: how often another number of last boards changes V2 Wide 48 Net's first lock, and what the change costs in the 48 measured futures."""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import words as w
B = w.measured(sys.argv[1].rstrip('/') + '/main.csv'); F = {}; lone = sum(len(b[0]) < 2 for b in B.values())
for f in sys.argv[2:]: F.update(w.words([f]))
keys = [b for b in B if b in F]; at, k, R = w.weigh([b[0] for b in keys]); cuts = [x[1:] for x in next(iter(F.values())) if x[0] == 'f']; pick = lambda b, c: int(np.nanargmin(F[b]['f' + c])); share = 1 - lone / len(B); base = [pick(b, cuts[0]) for b in keys]
print(f'{len(keys)} boards with a choice; percentages over all boards, those with one lock only included')
for c in cuts:
    p = [pick(b, c) for b in keys]; g = np.zeros(len(keys))
    for i, b in enumerate(keys):
        x, y = B[b][1][base[i]], B[b][1][p[i]]; m = min(len(x), len(y)); g[i] = (x[:m] - y[:m]).mean() if p[i] != base[i] else 0.
    v = np.array(w.ratio(g, np.ones(len(g)), at, k, R)) * 100 / w.PACE * share; d = np.array([np.nanmax(np.abs((F[b]['f' + c] - np.nanmin(F[b]['f' + c])) - (F[b]['f' + cuts[0]] - np.nanmin(F[b]['f' + cuts[0]])))) for b in keys]); t = np.array([F[b]['t' + c][0] for b in keys]); u = np.array([F[b]['t' + cuts[0]][0] for b in keys])
    print(f'{c:>4} last boards: another lock on {sum(a != b for a, b in zip(p, base))} boards ({100 * np.mean([a != b for a, b in zip(p, base)]) * share:.2f}%), saves {v[0]:+.3f}% [{v[1]:+.3f}, {v[2]:+.3f}] of the pace; time {100 * (np.median(t / u) - 1):+.1f}% (median of the ratios)')
