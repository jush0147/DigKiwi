"""Astra 2, #282 follow-up. Supply the pinned Wide 21 actions.csv on stdin."""
import csv
import hashlib
import sys
from collections import defaultdict,Counter

data = sys.stdin.read().strip()+'\n'
assert hashlib.sha256(data.encode()).hexdigest() == '371e8b4c785ea8629e6415d99e4e31491029411bdbd2be593345a5ee0bcb89f5'
types = 'IOTSZJL'
actions = defaultdict(list)
for row in csv.DictReader(data.splitlines()):
    u = types.index(row['U'])
    m = int(row['V_mask'])
    scores = list(map(int,row['n6_by_V_in_IOTSZJL'].split('/')))
    assert sum(scores)==int(row['n6_of_30']) and len(scores)==7
    assert not m>>u&1 and 5*m.bit_count()==int(row['n5_of_30'])
    assert all((m>>j&1) or not s for j,s in enumerate(scores))
    actions[u].append((m,scores))


def partitions(i,groups):
    if i==7:
        yield groups
        return
    for j in range(len(groups)):
        yield from partitions(i+1,groups[:j]+[groups[j]+[i]]+groups[j+1:])
    yield from partitions(i+1,groups+[[i]])


def value(u,group):
    # V is known at the second decision. Its class is revealed early.
    mask = sum(1<<j for j in group if j!=u)
    return max((5*(m&mask).bit_count(),sum(s[j] for j in group if j!=u))
               for m,s in actions[u])


def score(groups):
    pairs = [value(u,g) for g in groups for u in range(7)]
    return tuple(map(sum,zip(*pairs)))


def name(groups):
    return '|'.join(''.join(types[j] for j in g) for g in groups)


best = {}
count = Counter()
for groups in partitions(0,[]):
    k = len(groups)
    pair = score(groups)
    assert pair[0]==210
    count[k]+=1
    if k not in best or pair>best[k][0]:
        best[k] = (pair,[])
    if pair==best[k][0]:
        best[k][1].append(name(groups))
assert sum(count.values())==877
for k,(pair,ways) in sorted(best.items()):
    print(k,count[k],pair,len(ways),ways if k<=3 else ways[:1])
print('conflicting V pairs, one witness U per edge')
for i in range(7):
    for j in range(i+1,7):
        for u in range(7):
            a,b = value(u,[i]),value(u,[j])
            c = value(u,[i,j])
            if c[1]<a[1]+b[1]:
                print(types[i]+types[j],types[u],a[1]+b[1],c[1])
                break
# Original joint UV bit from #282.
pairs = []
for u,p in enumerate(types):
    for bit in (False,True):
        g = [j for j,v in enumerate(types) if ((p+v) in {'OZ','ZO','JZ','ZJ'})==bit]
        pairs.append(value(u,g))
print('UV bit',tuple(map(sum,zip(*pairs))))
