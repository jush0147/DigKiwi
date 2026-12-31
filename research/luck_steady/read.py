# read.py FILES..   ratio of `both` to `luck`, at the line and at the end, 95% by whole seeds
import sys, random
rows = {}
for f in sys.argv[1:]:
    for l in open(f):
        v = l.strip().split(',')
        at = v[1].endswith(':start')
        rows.setdefault(v[1], {})[int(v[0])] = (float(v[10 if at else -1]), v)
def ratio(a, b):
    seeds = sorted(rows[a].keys() & rows[b].keys())
    x, y = [rows[a][s][0] for s in seeds], [rows[b][s][0] for s in seeds]
    r, n, draws = random.Random(1), len(seeds), []
    for _ in range(10000):
        i = [r.randrange(n) for _ in range(n)]
        draws.append(sum(x[k] for k in i) / sum(y[k] for k in i))
    draws.sort()
    print(f"{a} / {b}: {sum(x) / sum(y):.3f} [{draws[250]:.3f}, {draws[9749]:.3f}]  {n} seeds, {sum(x) / n:.3e} and {sum(y) / n:.3e}, seeds in favour {sum(p > q for p, q in zip(x, y))}")
for k in ('both:start', 'both'):
    if k in rows:
        ratio(k, k.replace('both', 'luck'))
for k in sorted(rows):
    v = [x[1] for x in rows[k].values()]
    print(k, len(v), 'seeds, seconds a lock', round(sum(float(x[7]) for x in v) / len(v), 2), 'seconds', round(sum(float(x[6]) for x in v) / len(v)), *(('pieces and rows at the line', round(sum(float(x[11]) * float(x[10]) for x in v) / sum(float(x[10]) for x in v), 1), round(sum(float(x[12]) * float(x[10]) for x in v) / sum(float(x[10]) for x in v), 1)) if k.endswith('start') else ()))
