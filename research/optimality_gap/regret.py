"""Rows per lock left on the table, from paired rollouts. Usage: python3 regret.py CSV RATE [FUTURES]"""
import csv, math, statistics as st, sys
b = {}
for r in csv.DictReader(l for l in open(sys.argv[1]) if l[0] != '#'):
    b.setdefault(r['board'], []).append({k: float(x) for k, x in r.items() if k != 'board'})
rate, per = float(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else 64
def line(name, x):
    m, e = st.mean(x), st.stdev(x) / math.sqrt(len(x))
    print(f'{name}: {100 * m / rate:+.2f}% [{100 * (m - 1.96 * e) / rate:+.2f}, {100 * (m + 1.96 * e) / rate:+.2f}]')
print(len(b), 'boards')
# Pick on one half, price on the other, so the maximum never flatters the estimate.
# A switch needs a gain of z standard errors on the half that picks.
for z in (0, 1, 1.5, 2, 2.5, 3):
    out, n = [], 0
    for v in b.values():
        g = 0
        for x, y in (('first', 'second'), ('second', 'first')):
            ok = [r for r in v[1:] if r['var'] > 0 and r[x] - v[0][x] > z * math.sqrt(r['var'] * 2 / per)]
            if ok:
                top = max(ok, key=lambda r: r[x])
                g += (top[y] - v[0][y]) / 2
                n += 1
        out.append(g)
    line(f'switch beyond {z} se, {50 * n / len(b):.1f}% of boards', out)
if 'truth' in next(iter(b.values()))[0]:
    line('true loss', [-v[0]['truth'] for v in b.values()])
