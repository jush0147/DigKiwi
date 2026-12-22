"""Independently tabulate timing support and every timing subset for this finite root."""
import json
from collections import defaultdict,Counter
from itertools import combinations
from pathlib import Path
old=next(u for u in map(json.loads,open('target/roots')) if u['id']=='fresh.27.148')
assert old['holes']=='76368'
u=json.load(open('stress.in'))
assert u==dict(old,holes='76318',id='synthetic.27.148')
v=json.load(open('stress.out'))
print(u)
print('triggers',len(v['old']),'witnesses',len(v['hits']),'pairs',Counter((h[0],h[1]) for h in v['hits']))
assert set((h[0],h[1]) for h in v['hits'])=={('Hlll!','Hrr>!')}
# All positive scenarios use one and the same prefix. Hence association of a
# scenario to its successful slot set is legal after the second reveal.
cover=defaultdict(dict)
for a,b,j,f,k,q,x,r,path in v['hits']:
    for z in (u['q'] if q=='-' else q):
        for rr in (u['q'].replace(z,'') if r=='-' else r):
            cover[x,z,rr][j]=a+path
sets=Counter(tuple(sorted(m)) for m in cover.values())
print('support patterns, with -1 denoting no P')
for s,n in sorted(sets.items()):print(s,n)
essential=[(1,),(2,3),(4,)]
for s in essential:
    y=min(y for y,m in cover.items() if tuple(sorted(m))==s)
    print('disjoint support',s,y,sorted(cover[y].items()))
def weight(m):
    return sum(1 if x in (0,9) else 2 for (x,q,r),js in cover.items() if set(js)&(set(m)|{-1}))
for i in range(7):
    inds={j:weight(j) for j in combinations(range(6),i)}
    best=max(inds.values())
    print('size',i,'max',best,'of 480, best subsets',[j for j,w in inds.items() if w==best])
    if i==2:print(inds)
assert weight((1,2,4))==weight((1,3,4))==weight(range(6))==229
