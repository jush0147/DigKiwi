"""exam.py FILES..     Reads the lines of the example even_exam: how often each lock is picked over many draws of the futures. The value of a player on a board is the mean over its draws of the price of the picked lock
(exam of #212: 3,206 boards on 80 endless walks, prices from play without peeking), so the noise of a single draw is averaged out. Differences in percent of the pace over all boards; 95% by whole walks."""
import gzip, json, os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); T = 'IOTSZJL'
SP = {'I': [(1,0),(1,1),(1,2),(1,3)], 'O': [(1,1),(1,2),(2,1),(2,2)], 'T': [(1,0),(1,1),(1,2),(2,1)], 'S': [(1,0),(1,1),(2,1),(2,2)], 'Z': [(1,1),(1,2),(2,0),(2,1)], 'J': [(1,0),(1,1),(1,2),(2,0)], 'L': [(1,0),(1,1),(1,2),(2,2)]}
def cells(p, r):
    c = SP[p]
    for _ in range(r): c = [(-x, y) for y, x in c]
    a = min(y for y, _ in c); b = min(x for _, x in c); return [(y - a, x - b) for y, x in c]
def after(o, d):
    rows = list(o['rows']); g = o['garbage_rows']
    for y, x in cells(d['piece'], d['rotation']):
        assert not rows[y + d['row']] >> (x + d['column']) & 1; rows[y + d['row']] |= 1 << (x + d['column'])
    return sum(r << 10 * i for i, r in enumerate([r for r in rows[g:] if r != 1023])), T.index(o['current'] if d['inputs'][0] == 'Hold' else o['hold']), int(1023 in rows[:g])
E, P, ms = {}, {}, {}
for l in gzip.open(HERE + '/exam/prices.csv.gz', 'rt'):
    h, *r = l.strip().split('|')[0].split(';'); s, t = h.split(',')[:2]; E[s, int(t)] = [np.array(x.split(',')[1:], float) / 1000 for x in r]
for f in sys.argv[1:]:
    for l in open(f):
        s, t, v, o, *arms = l.rstrip('\n').split('\t'); o = json.loads(o); v = [tuple(map(int, q.split(',')[:3])) for q in v.split(';')]; price = E[s, int(t)]
        gain = [(lambda u, z: (u - z).mean())(price[0][:min(len(price[0]), len(c))], c[:len(price[0])]) for c in price]; P[s, int(t)] = a = {}
        for x in arms:
            n, r = x.split('=', 1); m, r = r.split(' ', 1); ms.setdefault(n, []).append(float(m)); c = np.zeros(len(v)); lost = 0
            for q in r.split('|'):
                k, d = q.split('*', 1); w = after(o, json.loads(d))
                if w in v: c[v.index(w)] += int(k)
                else: lost += int(k)
            a[n] = c @ gain / (c.sum() + lost), lost / (c.sum() + lost), 1 - (c.max() / (c.sum() + lost)), c / (c.sum() + lost)
keys = [k for k in E if k in P or len(E[k]) < 2]; names = list(next(iter(P.values()))); W = np.unique([k[0] for k in keys], return_inverse=True)[1]; m = W.max() + 1; R = np.random.default_rng(3).multinomial(m, np.ones(m) / m, 20000); N = np.bincount(W, minlength=m)
def ci(g): r = (R @ np.bincount(W, g, m)) / (R @ N); return '%+.3f%% [%+.3f, %+.3f]' % (g.mean(), *np.percentile(r, [2.5, 97.5]))
G = {n: np.array([P[k][n][0] * 100 / .535 if k in P else 0. for k in keys]) for n in names}
print(len(keys), 'boards,', len(P), 'with a choice,', m, 'walks')
for n in names: print(f'{n}: {np.mean(ms[n]):.0f} ms a lock; against the lock V2 Wide 48 Net plays with its usual draw {ci(G[n])}; picks without a price {100 * np.mean([P[k][n][1] for k in P]):.2f}%; picks other than its most common one {100 * np.mean([P[k][n][2] for k in P]):.1f}%')
for a, b in (('t7', 't0'), ('t1', 't0'), ('t3', 't1'), ('t7', 't3'), ('e12', 'r12'), ('e48', 'r48'), ('e192', 'r192'), ('r192', 'r48'), ('e48', 'r192')):
    if a in G and b in G: print(f'{a} minus {b}: {ci(G[a] - G[b])}')
