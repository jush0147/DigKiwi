"""whole.py FILE..     How much likelier is a finish within TARGET pieces for the player that bets on luck from the first lock? From `tail` with FREE and UNTIL: every group of copies gives one unbiased estimate a player of the mean
chance still open after so many locks. Groups are averaged, players compared over the same groups, and the groups drawn again for the intervals."""
import sys, numpy as np
G = {}
for f in sys.argv[1:]:
    for l in open(f):
        v = l.strip().split(',')
        if v[1] != 'start' and len(v) == 15 and l.endswith('\n'): G.setdefault((f, v[0]), {})[v[1].split(':')[0]] = [float(x) for x in v[3:]]
keep = [g for g in G.values() if len(g) == 2]; print(len(keep), 'groups of', len(G)); A = {k: np.array([g[k] for g in keep]) for k in ('plain', 'early')}
W = np.random.default_rng(1).integers(0, len(keep), (20000, len(keep))); m = {}
for k, x in A.items():
    v = x[:, 8]; b = m[k] = v[W].mean(1); w = v / v.sum()
    print(f'{k}: {v.mean():.3e} +-{b.std() / v.mean():.1%}; spread a copy {v.std() ** 2 / v.mean() ** 2 * x[0, 0]:.1f} (said {x[:, 7].mean():.1f}); {x[:, 3].sum() / 3600:.0f} h, {x[:, 4].mean():.2f} s a lock; topped out {x[:, 2].sum():.0f}; in the lucky games {w @ x[:, 9]:.2f} rows dug, {w @ x[:, 10]:.2f} pieces expected, above the line {w @ x[:, 11]:.0%}')
q = m['early'] / m['plain']; r = A['early'][:, 8].mean() / A['plain'][:, 8].mean(); lo, hi = np.percentile(q, [2.5, 97.5]); print(f'early against plain x{r:.3f} [{lo:.3f}, {hi:.3f}], log {np.log(r):+.3f} +-{np.log(q).std():.3f}')
h = [np.log(A['early'][i::2, 8].mean() / A['plain'][i::2, 8].mean()) for i in (0, 1)] if len(keep) > 3 else []; print('halves', ['%+.3f' % x for x in h])
