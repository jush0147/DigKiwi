"""short6.py DIR FILE..     Six-hole games of #402 (DIR/results of research/ties/strict): locks above the fewest with everything known, above the best legal play (exact), 95% by whole starts."""
import sys, csv, random
D = sys.argv[1] + '/results/'
known = {r[0]: int(r[5]) for r in csv.reader(open(D + 'known6.csv'))}
best = {r[0]: (float(r[2]), float(r[3])) for r in csv.reader(open(D + 'best6.csv')) if r[2] != '-' and len(r) > 3}
def read(f): return {l.split()[0]: int(l.split()[2].split(',')[-1]) for l in open(f)}
random.seed(1)
for f in sys.argv[2:]:
    g = {}
    for i, n in read(f).items():
        if i[:6] in best: g.setdefault(i[:6], []).append(n - known[i])
    price = {i: best[i][1] - best[i][0] for i in g}; m = lambda s: sum(sum(g[i]) for i in s) / sum(len(g[i]) for i in s); a = lambda s: m(s) - sum(price[i] * len(g[i]) for i in s) / sum(len(g[i]) for i in s)
    k = list(g); B = sorted([a([random.choice(k) for _ in k]) for _ in range(4000)])
    print(f, sum(map(len, g.values())), f'over known {m(k):.3f}, avoidable {a(k):.3f} [{B[100]:.3f}, {B[3900]:.3f}]')
