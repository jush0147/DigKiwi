"""read.py FILES..     Output of `second_level`. What the lock that was best in the futures of #212 (b) and the lock of #411's player (c) save against V2 Wide's own, when the quick follower or the player of #411 plays on. In % of the usual pace over all 3,206 boards of #212; 95% by whole walks (seeds)."""
import sys, collections, random
PACE, BOARDS = .535, 3206; D = {}
for f in sys.argv[1:]:
    for l in open(f):
        s, t, c, *x = l.rstrip('\n').split('\t'); r = {}
        for y in x: k, v = y.split('='); w, j = k.split(':'); r[w, int(j)] = [float(z) for z in v.split(',')]
        assert (s, t) not in D; D[s, t] = int(c), r
import gzip, os
B = {tuple(l.split('\t')[:2]): int(l.split('\t')[3]) for l in gzip.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'boards.tsv.gz'), 'rt')}
W = sorted({w for c, r in D.values() for w, _ in r}, key='quick net trials'.split().index); G = collections.defaultdict(lambda: collections.Counter()); mean = lambda v: sum(v) / len(v); n = collections.Counter()
for k, (c, r) in D.items():
    b = B[k]; n['boards'] += 1; n['b is another lock'] += b > 0; n['c is another lock'] += c > 0; n['b = c, another lock'] += b == c > 0
    for w in W:
        m = lambda j: mean(r[w, j]) if r else 0.
        G[k[0]][w, 'b'] += m(0) - m(b); G[k[0]][w, 'c'] += m(0) - m(c); G[k[0]][w, 'b over c'] += m(c) - m(b)
print(dict(n), 'of', len(B), 'boards with a choice;', len(G), 'walks; futures', {len(v) for c, r in D.values() for v in r.values()})
g = list(G.values()); share = len(D) / len(B); R = random.Random(1); draw = [R.choices(g, k=len(g)) for _ in range(4000)]
def ci(f): t = sorted(f(x) for x in draw); return f'{f(g):+.3f} [{t[100]:+.3f}, {t[3899]:+.3f}]'
tot = lambda x, k: sum(y[k] for y in x)
for w in W:
    for z in 'b', 'c', 'b over c': print(f'{w:7} plays on: {z:8} saves', ci(lambda x: 100 * tot(x, (w, z)) / PACE / BOARDS / share), '% of the pace')
for z in 'b', 'c':
    for w in W[1:]: print(f'{z}: saving with `{w}` over saving with `quick`', ci(lambda x: tot(x, (w, z)) / tot(x, ('quick', z))), '  difference', ci(lambda x: 100 * (tot(x, (w, z)) - tot(x, ('quick', z))) / PACE / BOARDS / share), '%')
