"""lucky_exam.py PRICES PICKS..     The exam of the games that go well: PICKS are lines of the example even_exam on the 6,456 boards of #271 (56 seeds of endless garbage, copies of a player with the lucky ones copied on),
PRICES the lines of `lucky_boards` for the same boards (research/batch/results/lucky-first-*, research/opus/batch). A lock's price is -log(mean(exp(-T c)))/T over 48 futures played on without peeking, c in rows with the luck
left in: T = 0 is the mean, T = 1.35 belongs to a goal of 165 locks, 1.67 to 156. A player's value on a board is the mean over its draws of the price of the picked lock. Differences in percent of the pace over all boards;
95% by whole seeds. `times` is exp(T x rows saved a lock x 140 locks): by how much a record would be likelier if every lock were like these."""
import json, os, sys, numpy as np
sys.argv, args = sys.argv[:1], sys.argv[1:]; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); src = open(os.path.join(sys.path[0], 'exam.py')).read(); exec(src[src.index('import gzip'):src.index('E, P, ms = ')])
C, order = {}, []
for l in open(args[0]):
    v = l.rstrip('\n').split('\t'); k = v[0], int(v[1]); order.append(k); C[k] = [(float(x.split(';')[0]), np.array([float(y) for y in x.split(';')[4].split(',')]) / 1000) for x in v[4:]] if len(v) > 5 else []
price = lambda c, h: -np.log(np.mean(np.exp(-h * (c - c.mean())))) / h + c.mean() if h else c.mean(); GOALS = (1.35, 1.67, .6, 0.); G, info = {}, {}; seen = set()
for l in (l for f in args[1:] for l in open(f)):
    s, t, v, o, *arms = l.rstrip('\n').split('\t'); k = s, int(t); seen.add(k); o = json.loads(o); v = [x.split(',') for x in v.split(';')]; c = C[k]; assert len(c) == len(v) and all(abs(float(x[3]) - y[0]) < .0006 for x, y in zip(v, c)), k
    v = [tuple(map(int, x[:3])) for x in v]; gain = {h: np.array([price(c[0][1][:len(x)], h) - price(x, h) for _, x in c]) for h in GOALS}
    for a in arms:
        n, r = a.split('=', 1); assert k not in G.get((n, 0.), {}), (n, k); m, r = r.split(' ', 1); w = np.zeros(len(v)); lost = 0
        for q in r.split('|'):
            i, d = q.split('*', 1); z = after(o, json.loads(d))
            if z in v: w[v.index(z)] += int(i)
            else: lost += int(i)
        p = w / (w.sum() + lost); info.setdefault(n, []).append((float(m), lost / (w.sum() + lost), 1 - p.max(), 1 - p[0], sum(p[i] for i, x in enumerate(c) if len(x[1]) < 48)))
        for h in GOALS: G.setdefault((n, h), {})[k] = p @ gain[h] / max(p.sum(), 1e-9) * 100 / .535
keys = [k for k in order if k in seen or not C[k]]; missing = len(order) - len(keys); assert all(len(g) == len(seen) for g in G.values()); S = np.unique([k[0] for k in keys], return_inverse=True)[1]; m = S.max() + 1; R = np.random.default_rng(3).multinomial(m, np.ones(m) / m, 20000); N = np.bincount(S, minlength=m)
def ci(g): r = (R @ np.bincount(S, g, m)) / (R @ N); return g.mean(), *np.percentile(r, [2.5, 97.5])
print(len(keys), 'boards,', len(seen), 'with a choice and picked on,', m, 'seeds;', missing, 'boards with a choice missing')
for n, x in info.items(): x = np.mean(x, 0); print(f'{n}: {x[0]:.0f} ms a lock; picks not among the priced locks {100 * x[1]:.2f}%, other than its most common one {100 * x[2]:.1f}%, other than the first {100 * x[3]:.1f}%, priced in 12 futures only {100 * x[4]:.2f}%')
val = lambda n, h: np.array([G[n, h].get(k, 0.) for k in keys])
for a, b in [(a, b) for a, b in (('e48', 'r48'), ('le', 'lr'), ('lr', 'r48'), ('le', 'e48')) if a in info and b in info]:
    for h in GOALS: d = ci(val(a, h) - val(b, h)); print(f'{a} minus {b}, T {h}: ' + '%+.3f%% [%+.3f, %+.3f]' % d + (' = %.3f [%.3f, %.3f] times' % tuple(np.exp(h * 140 * x * .00535) for x in d) if h else ''))
    d = val(a, 1.35) - val(b, 1.35); print('   T 1.35, two halves of the seeds: %+.3f%% %+.3f%%' % tuple(d[S % 2 == i].mean() for i in (0, 1)))
