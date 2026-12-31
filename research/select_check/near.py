"""near.py EXAM #395.tsv     Neon's #395 (rollouts only where the second move is within 0.1 row) against the Trial of the console on the same 3,206 boards. EXAM is the priced exam of #212 (main.csv),
the other file usel100_4pps.tsv of #395. The Trial's picks are picks_wide.tsv.gz here. Afterwards, not registered."""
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
E, A, B = {}, {}, {}
for l in open(sys.argv[1]):
    h, *r = l.strip().split('|')[0].split(';'); s, t = h.split(',')[:2]; E[s, int(t)] = [np.array(x.split(',')[1:], float) / 1000 for x in r]
for l in open(sys.argv[2]):
    s, t, v, o, *r = l.rstrip('\n').split('\t'); o = json.loads(o); v = [tuple(map(int, q.split(',')[:3])) for q in v.split(';')]
    A[s, int(t)] = {n: v.index(after(o, json.loads(q.split(' ', 1)[1]))) for n, q in (x.split('=', 1) for x in r)}
for l in gzip.open(HERE + '/picks_wide.tsv.gz', 'rt'):
    s, t, *r = l.rstrip('\n').split('\t'); B[s, int(t)] = {n: [float(z) for z in v.split(',')].index(-1) for n, v in (x.split('=') for x in r) if n in ('shipped', 'sel_wide', 'sel_v2')}
keys = list(E); W = np.unique([k[0] for k in keys], return_inverse=True)[1]; m = W.max() + 1; R = np.random.default_rng(3).multinomial(m, np.ones(m) / m, 20000); N = np.bincount(W, minlength=m)
def ci(g): r = (R @ np.bincount(W, g, m)) / (R @ N); return '%+.3f%% [%+.3f, %+.3f]' % (g.mean(), *np.percentile(r, [2.5, 97.5]))
def gain(P, n):
    g = np.zeros(len(keys))
    for i, k in enumerate(keys):
        if k in P and P[k][n] != P[k]['shipped']: u, z = E[k][P[k]['shipped']], E[k][P[k][n]]; q = min(len(u), len(z)); g[i] = (u[:q] - z[:q]).mean() * 100 / .535
    return g
print(len(keys), 'boards,', m, 'walks; the same', len(A), 'with a choice:', set(A) == set(B), '; the ordinary move agrees on', sum(A[k]['shipped'] == B[k]['shipped'] for k in A))
for n in ('usel100_4pps_p00', 'usel100_4pps_p05'): print(n, 'other lock on', sum(A[k][n] != A[k]['shipped'] for k in A), ci(gain(A, n)))
for n in ('sel_wide', 'sel_v2'):
    print(n, 'other lock on', sum(B[k][n] != B[k]['shipped'] for k in B), ci(gain(B, n)), '; usel100_4pps_p05 minus it', ci(gain(A, 'usel100_4pps_p05') - gain(B, n)), '; they differ on', sum(A[k]['usel100_4pps_p05'] != B[k][n] for k in A), '; both leave the ordinary move on', sum(A[k]['usel100_4pps_p05'] != A[k]['shipped'] and B[k][n] != B[k]['shipped'] for k in A))
