"""an.py OLD NEW     What the wide search misses (OLD: results of #141, widths 60 to 30,000) against the exact fewest (NEW: d.6 d.8 d.10 d.12), and what that would mean for a whole game if it went on in the same way. True pieces and holes known: not a live result."""
import random, sys, os
O, N = sys.argv[1:3]; R = random.Random(5); ids = [l.split()[0] for l in open(O + '/e12.in')]; W = {}; E = {}
for d in (6, 8, 10, 12, 14):
    for w in (60, 600, 3000, 30000):
        if os.path.exists(f'{O}/f{d}-{w}.txt'): W[d, w] = dict(zip(ids, map(int, open(f'{O}/f{d}-{w}.txt'))))
    if d < 14: E[d] = {x[0]: int(x[5]) for x in (l.split(',') for l in open(f'{N}/d.{d}')) if x[5] != '0'}
def ci(v, n=4000):
    b = sorted(sum(R.choices(v, k=len(v))) / len(v) for _ in range(n)); return '%.3f [%.3f, %.3f]' % (sum(v) / len(v), b[int(.025 * n)], b[int(.975 * n)])
for d in E:
    print(f'{d} holes, {len(E[d])} games: fewest', ci(list(E[d].values())))
    for w in (60, 600, 3000, 30000):
        if (d, w) in W: print(f'   width {w} misses', ci([W[d, w][i] - E[d][i] for i in E[d]]), '| is the fewest in %.0f%%' % (100 * sum(W[d, w][i] == E[d][i] for i in E[d]) / len(E[d])))
c = [i for i in ids if i in E[12]]; miss = lambda d, w, i: W[d, w][i] - E[d][i]
for a, b in ((6, 8), (8, 10), (10, 12), (6, 12)): print(f'per hole, {a} to {b}: fewest', ci([(E[b][i] - E[a][i]) / (b - a) for i in c]), '| missed by width 3000', ci([(miss(b, 3000, i) - miss(a, 3000, i)) / (b - a) for i in c]))
print('width 3000 above width 30000 at 10, 12, 14 holes:', *(ci([W[d, 3000][i] - W[d, 30000][i] for i in ids]) for d in (10, 12, 14)), sep='\n   ')
print('width 30000 per hole, 10 to 12 and 12 to 14:', ci([(W[12, 30000][i] - W[10, 30000][i]) / 2 for i in ids]), ci([(W[14, 30000][i] - W[12, 30000][i]) / 2 for i in ids]))
print('is the miss speeding up? (10 to 12) minus (8 to 10), per hole:', ci([(miss(12, 3000, i) - 2 * miss(10, 3000, i) + miss(8, 3000, i)) / 2 for i in c]))
print('ROUGH: missed by width 3000 over 100 holes, if every later hole missed as much as 6 to 12 do:', ci([miss(12, 3000, i) + 88 * (miss(12, 3000, i) - miss(6, 3000, i)) / 6 for i in c]))
print('ROUGH: fewest over 100 holes, if every later hole cost as much as 6 to 12 do:', ci([E[12][i] + 88 * (E[12][i] - E[6][i]) / 6 for i in c]))
