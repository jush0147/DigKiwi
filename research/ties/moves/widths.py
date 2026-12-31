"""widths.py PREFIX HOLES     Short games of short.py played by beams 1, 2, 4 and 8 times as wide (files PREFIX<width>.<HOLES>): mean difference to the usual width, 95% by whole openings."""
import sys, random, os
def rd(f): return {l.split()[0]: int(l.split()[2].split(',')[-1]) for l in open(f)}
a = rd(f'{sys.argv[1]}1.{sys.argv[2]}'); print(f'{sys.argv[2]} holes, usual width: mean {sum(a.values()) / len(a):.4f} over {len(a)} games')
for w in 2, 4, 8:
    f = f'{sys.argv[1]}{w}.{sys.argv[2]}'
    if not os.path.exists(f): continue
    b = rd(f); g = {}
    for k in b: g.setdefault(k.split('.')[0], []).append(b[k] - a[k])
    v = [(sum(x), len(x)) for x in g.values()]; r = random.Random(1); m = lambda s: sum(x for x, _ in s) / sum(n for _, n in s); t = sorted(m(r.choices(v, k=len(v))) for _ in range(10000)); d = [y for x in g.values() for y in x]
    print(f'{w} times: {m(v):+.4f} [{t[250]:+.4f}, {t[9749]:+.4f}] over {len(b)} games, {len(v)} openings; shorter {sum(y < 0 for y in d)}, longer {sum(y > 0 for y in d)}')
