"""Astra 2, table-only check of #277. Pipe board29.csv on stdin."""
import csv
import hashlib
import itertools
import sys

data = sys.stdin.read().strip()+'\n'
assert hashlib.sha256(data.encode()).hexdigest() == '6b53b6c129fa288176d750753c0ee00d3aba80ffcc4d35640a143e45282c4ab6'
raw = list(csv.DictReader(data.splitlines()))
holes = (0,1,3,4,5,6,7,8,9)
rows = range(43)
assert [int(z['index']) for z in raw] == list(rows)
v = [{h:int(z['h'+str(h)]) for h in holes} for z in raw]
assert all(sum(v[i].values()) == int(raw[i]['sum']) for i in rows)


def best(hs):
    vals = [sum(u[h] for h in hs) for u in v]
    return max(vals), [i for i,a in enumerate(vals) if a==max(vals)]


print('fixed', best(holes))
opt = {h:best([h]) for h in holes}
bound = sum(m for m,_ in opt.values())
print('each', [m for m,_ in opt.values()], 'total', bound)
for h in (0,1,3,8,9):
    print('argmax', h, opt[h][1])
pairs = {(i,j):sum(max(v[i][h],v[j][h]) for h in holes)
         for i,j in itertools.combinations(rows,2)}
print('optimal pairs', [p for p,s in pairs.items() if s==bound])
print('best retaining 31', max(s for p,s in pairs.items() if 31 in p))
print('best omitting 8', max(s for p,s in pairs.items() if 8 not in p))
# Each complementary pair is represented once by the side containing h=0.
scores = {}
for n in range(1, 1<<len(holes)):
    if n%2==0 or n==511:
        continue
    a = tuple(h for j,h in enumerate(holes) if n>>j&1)
    b = tuple(h for h in holes if h not in a)
    scores[a,b] = best(a)[0]+best(b)[0]
assert len(scores)==255
print('partitions tested', len(scores), 'optimal', sum(s==bound for s in scores.values()))
for (a,b),s in scores.items():
    if s==bound:
        print(a,b)
print('best singleton', max(s for (a,b),s in scores.items() if min(len(a),len(b))==1))
