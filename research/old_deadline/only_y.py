"""Same conditional marginals Y and J. Can only the second new hole alter the risk?"""

from sweep import cases,evaluate
from collections import defaultdict
import json,sys
expanded='--pool' in sys.argv
roots=map(json.loads,open('target/pool')) if expanded else cases()
source='target/broad' if expanded else 'target/third'
for a,z in zip(roots,map(json.loads,open(source)),strict=True):
    if not any(tag[0]==10 for h,rr in z['table'] for tag,v in rr):continue
    rows=list(evaluate(0,a,z,None))
    if rows[-1]['S']>1:continue
    d=defaultdict(list)
    for x,y,q,_,t in rows[:-1]:
        if t[0]>t[-6]:d[x,t[0],t[-6]].append((y,t))
    for (x,Y,J),arms in sorted(d.items()):
        for y,u in arms:
            for w,v in arms:
                if u[-5]>v[-5]:
                    print(a['holes'],x,y,w,Y,J,*u[1:6],*v[1:6])
