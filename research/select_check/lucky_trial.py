"""lucky_trial.py BOARDS DECISIONS..     What the players of `select_choice` save on the boards of the lucky games, on average and by the lucky price, each against the shipped player. 95% by whole games."""
import sys, os, json, numpy as np
H = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); sys.path[:0] = [os.path.join(H, 'headroom')]; from lucky import read, price, PACE, LOCKS
src = open(os.path.join(H, 'prefix_check', 'map.py')).read().split('gone =')[0]; exec(src)                      # after(): the board, hand and dig a decision leads to
A = {}
for f in sys.argv[2:]:
    for l in open(f):
        s, t, v, o, *w = l.rstrip('\n').split('\t'); o = json.loads(o); v = [tuple(int(x) for x in q.split(',')[:3]) for q in v.split(';')]; A[s, t] = {n: (v.index(a) if (a := after(o, json.loads(r.split(' ', 1)[1]))) in v else -1) for n, r in (x.split('=', 1) for x in w)}
R = [(v[0], v[1], r) for v, r in zip((l.split('\t', 2) for l in open(sys.argv[1])), read([sys.argv[1]]))]; seeds = sorted({r[0] for r in R}); at = np.array([seeds.index(r[0]) for r in R]); names = list(next(iter(A.values())))
missing = [k for k in ((s, t) for s, t, (_, said, _) in R if len(said) > 1) if k not in A]; assert not missing, len(missing)
r = np.random.default_rng(1); B = np.array([np.bincount(r.integers(0, len(seeds), len(seeds)), minlength=len(seeds)) for _ in range(20000)]); size = np.bincount(at, minlength=len(seeds))
def say(g): m = (B @ np.bincount(at, g, len(seeds))) / (B @ size); return '%+.2f%% [%+.2f, %+.2f]' % tuple(100 / PACE * v for v in (g.mean(), *np.percentile(m, [2.5, 97.5])))
G = {n: {} for n in names}; un = dict.fromkeys(names, 0); other = dict.fromkeys(names, 0)
for n in names:
    for k in ('average', 1.67, 1.35):
        g = np.zeros(len(R))
        for i, (s, t, (_, said, x)) in enumerate(R):
            if len(said) < 2: continue
            j = A[s, t][n]; bad = j < 0 or len(x[j][2]) < 48
            if k == 'average': un[n] += bad; other[n] += j != 0
            if j == 0 or bad: continue
            g[i] = x[0][2].mean() - x[j][2].mean() if k == 'average' else price(x[0][3], k) - price(x[j][3], k)
        G[n][k] = g
print(f'{len(R)} boards of {len(seeds)} games, {len(A)} with a choice')
for n in names: print(f'{n:9} another lock than the shipped player on {other[n] / len(R):.1%} (not measured {un[n]}); ' + '; '.join(f'{k} {say(g)}' for k, g in G[n].items()))
for a, b in [(a, b) for a in names for b in names if (a, b) in (('sel_v2', 'base'), ('sel_v2', 'sel_wide'), ('sel_wide', 'base'))]: print(f'{a} minus {b}: ' + '; '.join(f'{k} {say(G[a][k] - G[b][k])}' for k in G[a]))
