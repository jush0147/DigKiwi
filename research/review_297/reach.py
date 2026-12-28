"""reach.py SEED SECONDS     Independent check of the protected-prefix claim of #297 by whole enumeration, own shapes and own line clears. Random common floors, two random upper parts,
random holes; every sequence of digs up to K. Measured: the first dig that touches a row from above the floor, against B; and whether both boards admit the same trees while B > 3k."""
import sys, time, random, collections
SH = {'I': ['0,0 0,1 0,2 0,3', '0,0 1,0 2,0 3,0'], 'O': ['0,0 0,1 1,0 1,1'], 'T': ['0,0 0,1 0,2 1,1', '0,1 1,0 1,1 1,2', '0,0 1,0 2,0 1,1', '0,1 1,1 2,1 1,0'], 'S': ['0,0 0,1 1,1 1,2', '0,1 1,1 1,0 2,0'], 'Z': ['0,1 0,2 1,0 1,1', '0,0 1,0 1,1 2,1'], 'J': ['0,0 0,1 0,2 1,0', '0,0 0,1 1,1 2,1', '0,2 1,0 1,1 1,2', '0,0 1,0 2,0 2,1'], 'L': ['0,0 0,1 0,2 1,2', '0,1 1,1 2,1 2,0', '0,0 1,0 1,1 1,2', '0,0 0,1 1,0 2,0']}
FEET = []                                                      # shapes with a single lowest cell, as (piece, [(rows up, column from the foot)..])
for p, l in SH.items():
    for k, s in enumerate(l):
        c = [tuple(map(int, x.split(','))) for x in s.split()]; low = [x for y, x in c if y == 0]
        if len(low) == 1: FEET.append((p + str(k), [(y, x - low[0]) for y, x in c if y]))
def digs(rows, hole):                                          # rows: (bits, came from above the floor)
    for name, c in FEET:
        if all(0 <= hole + x < 10 for _, x in c) and all(y > len(rows) or not rows[y - 1][0] >> (hole + x) & 1 for y, x in c):
            new = list(rows); up = False
            for y, x in c:
                while len(new) < y: new.append((0, True))
                up |= new[y - 1][1]; new[y - 1] = (new[y - 1][0] | 1 << hole + x, new[y - 1][1])
            yield name, tuple(r for r in new if r[0] != 1023), up
def first(rows, holes, k):                                     # the least number of digs with a contact above, up to k
    layer = {rows}
    for d in range(k):
        nxt = set()
        for r in layer:
            for _, n, up in digs(r, holes[d]):
                if up: return d + 1
                nxt.add(n)
        layer = nxt
        if not layer: return None
def same(a, b, holes, k):
    layer = {(a, b)}
    for d in range(k):
        nxt = set()
        for x, y in layer:
            p, q = [{n: (r, u) for n, r, u in digs(z, holes[d])} for z in (x, y)]
            if p.keys() != q.keys(): return False
            nxt |= {(p[n][0], q[n][0]) for n in p}
        layer = nxt
    return True
g = random.Random(int(sys.argv[1])); end = time.time() + float(sys.argv[2]); T = collections.Counter(); worst = []
def row(v): return 1023 & ~sum(1 << c for c in g.sample(range(10), v))
def up(): return tuple((row(g.randint(1, 9)), True) for _ in range(g.randint(0, 2)))
while time.time() < end:
    v = [g.choice([1, 1, 2, 2, 3, 4, 5]) for _ in range(g.randint(1, 5))]; floor = tuple((row(x), False) for x in v); s = sorted((x - 1 for x in v), reverse=True); B = 1 + sum(v) - sum(s[:2]); K = min(5, (B + 2) // 3 + 1)
    holes = [g.randrange(10)]
    while len(holes) < K: h = g.randrange(10); holes += [h] * (h != holes[-1])
    # steer the holes under open cells so that digs exist
    a, b = floor + up(), floor + up(); T['boards'] += 1
    for z in (a, b):
        m = first(z, holes, K)
        if m is None: T['never touched'] += 1; continue
        T['touched'] += 1; T['too early'] += 3 * m < B; T['at the bound'] += m == (B + 2) // 3; T[f'B {B} first at dig {m}'] += 1
    k = min(K, (B - 1) // 3)
    if k: T['pairs compared'] += 1; T['trees differ within the claim'] += not same(a, b, holes, k)
print(dict(sorted(T.items())))
