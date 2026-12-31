"""short.py HOLES FILE..     Penalized searches on the short games of #402, against the exact best legal play (5, 6 holes) or the bracket (8). FILE: id,locks,fair from `limit` with SHORT=HOLES. 95% by whole starts.
Each draw is compared with the known minimum of the same draw, so most of the luck cancels: D - L = mean(fair - known) - mean(L - E known)."""
import sys, random, gzip, os
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../ties/strict/results/'); H = sys.argv[1]
op = lambda f: (gzip.open if f.endswith('gz') else open)(R + f, 'rt')
known = {p[0]: int(p[5]) for p in (l.split(',') for l in op(f'known{H}.csv'))}
best = {p[0]: float(p[3]) - float(p[2]) for p in (l.split(',') for l in op(f'best{H}.csv')) if p[3] != '-'} if H in '56' else {}
def ci(k):
    k = list(k.values()); m = lambda z: sum(map(sum, z)) / sum(map(len, z)); random.seed(1)
    b = sorted(m(random.choices(k, k=len(k))) for _ in range(2000)); return f'{m(k):+.3f} [{b[50]:+.3f}, {b[1949]:+.3f}]'
for f in sys.argv[2:]:
    a, n = {}, {}; bad = 0
    for l in open(f):
        i, locks, fair = l.split(',')[:3]
        if best and i[:6] not in best or i not in known: continue
        bad += int(locks) < known[i]
        a.setdefault(i[:6], []).append(float(fair) - known[i] - best.get(i[:6], 0)); n.setdefault(i[:6], []).append(int(locks) - known[i])
    print(f'{os.path.basename(f):28} {sum(map(len, a.values())):4} games  penalized - {"best legal" if best else "known"} {ci(a)}   locks - known {ci(n)}' + (f'  BELOW KNOWN {bad}' if bad else ''))
