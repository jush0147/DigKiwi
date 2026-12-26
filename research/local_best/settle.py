"""Does V2 Wide lose by leaving the locally best first lock? settle.py settle.csv cases.log"""
import sys, random, statistics as st
from collections import defaultdict
runs, word = defaultdict(list), {}
for l in open(sys.argv[1]):
    k, f, *v = l.strip().split(',')
    if f == 'word': word[k] = list(map(float, v))
    else: runs[k].append(list(map(float, v)))
log = {l.split(' ', 1)[0]: l.strip().split(' ', 3) for l in open(sys.argv[2])}
PIECES = 1 / .53
rows = []
for k, r in runs.items():
    j = min(range(1, len(word[k])), key=lambda i: word[k][i])
    d = [(x[j] - x[0]) * PIECES for x in r]
    rows.append((k, st.mean(d), st.stdev(d) / len(d) ** .5, int(log[k][1]), int(log[k][2]), log[k][3]))
R = random.Random(1)
def ci(v):
    s = sorted(st.mean(R.choices(v, k=len(v))) for _ in range(20000))
    return f'{st.mean(v):+.2f} [{s[500]:+.2f}, {s[19500]:+.2f}]'
print('locally best lock costs more than V2 Wide\'s, pieces; orders of 24 each reaches')
for k, m, e, a, b, x in sorted(rows, key=lambda r: r[1]): print(f'{k:14} {m:+.2f} +- {e:.2f}   {a:2} -> {b:2}   {x}')
print('all', len(rows), ci([r[1] for r in rows]))
print('V2 Wide better by 2 errors in', sum(r[1] > 2 * r[2] for r in rows), ', local better in', sum(r[1] < -2 * r[2] for r in rows))
for name, f in (('local best sure or nearly (>= 20 of 24)', lambda r: r[4] >= 20), ('fewer than 20', lambda r: r[4] < 20)):
    v = [r[1] for r in rows if f(r)]; print(name, len(v), ci(v))
