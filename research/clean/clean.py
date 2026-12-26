"""What V2 Wide said before the swapped locks of #185 against what happened in the next twelve locks. Regret is cut at 1.265 rows in every imagined future."""
import csv, numpy as np, sys
G = {r['i']: r for r in csv.DictReader(open(sys.argv[1] + '/games.csv'))}; rng = np.random.default_rng(1)
for f in sys.argv[2:]:
    R = [l.strip().split(',') for l in open(f)]; seen = [r for r in R if r[2] != 'NaN']
    gap = np.array([float(r[2]) - float(r[1]) if r[2] != 'NaN' else np.nan for r in R]); d = np.array([-int(G[r[0]]['d12']) for r in R]); p = np.array([int(G[r[0]]['sub']) - int(G[r[0]]['wide']) for r in R])
    alt = np.array([float(r[2]) + 1.265 if r[2] != 'NaN' else np.nan for r in R]); own = np.array([float(r[1]) + 1.265 for r in R])
    print(f, len(R), 'swaps; own lock is its best now', sum(r[1] == r[3] for r in R), '; swapped lock not among those it scored', np.isnan(gap).sum(), '; swapped lock better by its own word', (gap < 0).sum())
    print('  regret of its own lock %.2f, of the swapped %.2f (at the cut, 1.2 or more: %d)' % (own.mean(), np.nanmean(alt), (alt >= 1.2).sum()))
    for name, k in (('not scored', np.isnan(gap)), ('worse by 0.7 rows or more', gap >= .7), ('0.3 to 0.7', (gap < .7) & (gap >= .3)), ('less than 0.3', gap < .3)):
        if k.sum(): b = d[k][rng.integers(0, k.sum(), (10000, k.sum()))].mean(1); print(f'  {name:28} {k.sum():3} said {np.nanmean(gap[k]) if not np.isnan(gap[k]).all() else float("nan"):.2f}, really lost {d[k].mean():.2f} [{np.percentile(b, 2.5):.2f}, {np.percentile(b, 97.5):.2f}] rows in 12 locks, {p[k].mean():+.2f} pieces')
