"""Separate necessary-condition check of retrospective re-entry.

Enumerate the first two locks using plain cell occupancy and support.
Relax all later placements to an unordered multiset of projections.
"""
from pathlib import Path
from collections import Counter
from functools import lru_cache
import json,gzip,sys
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'column_return'))
from columns import forms
tape=[row for row in map(json.loads,gzip.open(here.parent/'flux/evidence/15818451016100473251.jsonl.gz')) if 'selected'in row]
F=dict(forms(10))
def counts(a):
    return tuple(sum(m>>i&1 for m in a)for i in range(10))
V={p:sorted(set(counts(rows)for (q,_,_),rows in F.items()if p==q))for p in 'IOTSZJL'}
def sub(a,b):
    return tuple(x-y for x,y in zip(a,b,strict=True))
def pair(o):
    holes=[1023^m for m in reversed(o['rows'][:o['g']])]
    original=o['rows'][o['g']:]
    while original and not original[-1]:original.pop()
    def walk(t,a,r,d,path):
        if t==2:
            if d:
                yield path,a,d,r
            return
        piece=o['cur']if t==0 else o['q'][0]
        buf=a+[0]*4
        for (p,rot,x),shape in F.items():
            if p not in (piece,r):continue
            for y in range(-1,len(a)+1):
                if y<0 and shape[0]!=holes[d]:continue
                if y>=0 and not any(m&(buf[y+j-1]if y+j else 1023^holes[d])for j,m in enumerate(shape)):continue
                if any(m&buf[y+j]for j,m in enumerate(shape)if y+j>=0):continue
                b=buf.copy()
                for j,m in enumerate(shape):
                    if y+j>=0:b[y+j]|=m
                b=[m for m in b if m!=1023]
                while b and not b[-1]:b.pop()
                yield from walk(t+1,b,r if p==piece else piece,d+(y==-1),path+[(p,rot,x,y)])
    yield from walk(0,original,o['hold'],0,[])

@lru_cache(maxsize=None)
def pack(pieces,v):
    if not pieces:return not any(v)
    for u in V[pieces[0]]:
        w=sub(v,u)
        if min(w)>=0 and pack(pieces[1:],w):return True
    return False
def check(t,criterion,k,game=tape):
    o=game[t]
    start=counts(o['rows'][o['g']:])
    end=game[t+k]
    n=counts(end['rows'][end['g']:])
    d=o['remaining']-end['remaining']
    total=[0]*5
    survive=[]
    for path,a,q,r in pair(o):
        now=counts(a)
        if criterion=='clean'and sum(now)>sum(start):continue
        total[0]+=1
        supply=[r]+o['q'][1:k-1]
        if end['hold'] not in supply or q>d or d-q>k-2:continue
        supply.remove(end['hold'])
        total[1]+=1
        diff=sum(now)+4*(k-2)-(d-q)-sum(n)
        assert diff%10==0
        if diff<0:continue
        total[2]+=1
        holes=counts([1023^m for m in reversed(o['rows'][o['g']-d:o['g']-q])])
        v=tuple(x+diff//10+h for x,h in zip(sub(n,now),holes))
        if min(v)<0:continue
        total[3]+=1
        if not pack(''.join(sorted(supply)),v):continue
        total[4]+=1
        survive.append(path)
    return [criterion,t,k,total,survive]
if __name__=='__main__':
    print(json.dumps([check(t,m,k) for m,ts in [('clean',[88,100,114,133]),('dig',[88,133])]for t in ts for k in range(2,7)]))
