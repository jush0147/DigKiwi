"""Measure one-step obstruction certificates against forward gravity BFS."""
from rotations import prepare
from functools import cache
from collections import Counter,defaultdict
import json,sys
@cache
def precursors(p,r,x,h):
    poses,moves=prepare(p)
    def shape(i,y,z):return tuple((a+y,b+z)for a,b in poses[i])
    goal=shape(r,-1,x)
    assert [j for i,j in goal if i<0]==[h]
    extra=set()
    for t in range(4):
        if poses[t]!=poses[r]:continue
        for dy,dx in [(1,0),(0,1),(0,-1)]:
            extra.add(shape(t,dy-1,dx+x))
        for i,kicks in moves[t]:
            for dy,dx in kicks:
                extra.add(shape(i,-1-dy,x-dx))
    other={v for v in extra if v!=goal and all(0<=j<10 and (i>=0 or (i==-1 and j==h))for i,j in v)}
    return {sum(1<<(10*i+j)for i,j in v if i>=0 and (i,j)not in goal)for v in other}
def measure(lines):
    stats=defaultdict(Counter)
    first={}
    counts=[]
    for line in lines:
        i,t,g,h,cap,sources,cases=json.loads(line)
        z=sum(m<<(10*j)for j,m in enumerate(cap))
        while len(counts)<=i:counts.append(Counter())
        counts[i]['states']+=1
        for p,r,x,dist in cases:
            allowed=precursors(p,r,x,h)
            impossible=all(z&m for m in allowed)
            pair=p in 'SZ'and bool(z>>(10+h)&1)and bool(z>>(20+h+(-1 if p=='S'else 1))&1)
            assert not pair or impossible
            assert not impossible or dist is None
            rows=min((k for k in range(1,10)if all(z&m&((1<<(10*k))-1)for m in allowed)),default=None)
            assert bool(rows)==impossible
            keys=['supported']
            if dist is None:keys.append('unreachable')
            if pair:keys.append('pair')
            if impossible:keys+=['certified','rows_'+str(rows)]
            for k in ['all',p]+(['playableType']if p in sources else []):
                stats[k].update(keys)
            counts[i].update(keys)
            if pair or impossible or dist is None:
                first.setdefault((p,'pair'if pair else'certified'if impossible else'missed'),[i,t,h,cap,p,r,x])
    return dict(totals=stats,games=counts,examples=list(first.values()))
if __name__=='__main__':print(json.dumps(measure(sys.stdin),indent=2))
