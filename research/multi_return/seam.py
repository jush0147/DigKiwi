"""Recover global time with minimum pairwise overlap queries. All costs are non-digs."""
from collections import Counter,deque
from itertools import combinations
from statistics import median
import json,sys

def record(s,w):
    n=s.count('D')
    d=0
    anchors=[0]
    a=[0]
    ends=[0]
    for t,c in enumerate(s):
        if c=='D':
            d+=1
            ends.append(t+1)
        elif c=='Z' and d>anchors[-1] and n-d>=w:
            a.append(t+1)
            anchors.append(d)
    b=[ends[j+w] for j in anchors]
    costs=[v-u-w for u,v in zip(a,b)]
    p=[0]
    for c in s:p.append(p[-1]+(c!='D'))
    gaps=sum(p[r]-p[l] for l,r in zip(b,a[1:]+[len(s)]) if l<r)
    overlaps={(i,j):p[u]-p[v] for i,u in enumerate(b) for j,v in enumerate(a) if i<j and u>v}
    assert len(s)==n+gaps+sum(costs)-sum(z for (i,j),z in overlaps.items() if i+1==j)
    return anchors,costs,gaps,overlaps

def chain(d,w):
    out=[0]
    i=0
    while i+1<len(d):
        j=i+1
        while j+1<len(d) and d[j+1]<d[i]+w:j+=1
        out.append(j)
        i=j
    return out

def recover(n,w,d,y,u,overlaps):
    take=chain(d,w)
    part=[(i,j) for i,j in zip(take,take[1:]) if d[j]<d[i]+w]
    total=n+u+sum(y[i] for i in take)-sum(overlaps[p] for p in part)
    return total,take,part

def geometry(n,w,d):
    # Every non-anchor depth has one free slot. Each positive anchor depth has
    # two, immediately before and after the Z that created the anchor.
    slots=[]
    left={}
    right={}
    for i in range(n):
        left[i]=len(slots)
        if i in d and i:slots.append((i,0))
        right[i]=len(slots)
        slots.append((i,1))
    left[n]=len(slots)
    intervals=[(right[i],left[i+w]) for i in d]
    covered=set(j for a,b in intervals for j in range(a,b))
    prefix=[0]
    for j in range(len(slots)):prefix.append(prefix[-1]+int(j in covered))
    return slots,covered,[(prefix[a],prefix[b]) for a,b in intervals]

def distances(edges,root):
    inf=float('inf')
    n=len(edges)
    x=[inf]*n
    x[root]=0
    for _ in range(n):
        changed=False
        for i,arcs in enumerate(edges):
            if x[i]==inf:continue
            for j,y in arcs:
                if x[i]+y<x[j]:
                    x[j]=x[i]+y
                    changed=True
        if not changed:
            assert max(x)<inf
            return x
    raise ValueError('inconsistent interval costs')

def range_of(n,w,d,y,u,extra=None,force=None):
    slots,cov,spans=geometry(n,w,d)
    size=len(cov)
    edges=[[] for _ in range(size+1)]
    for j in range(1,size+1):edges[j].append((j-1,0))
    def measure(a,b,cost):
        assert cost>=0
        edges[a].append((b,cost))
        edges[b].append((a,-cost))
    for i,(a,b) in enumerate(spans):
        measure(a,b,y[i]-sum(d[i]<t<d[i]+w for t in d))
    if extra:
        for (i,j),amt in extra.items():
            assert d[i]<d[j]<d[i]+w
            measure(spans[j][0],spans[i][1],amt-sum(d[j]<t<d[i]+w for t in d))
    outside=sum(v-u0>=w for u0,v in zip(d,d[1:]))
    gap_free=u-outside
    base=n+len(d)-1+gap_free
    if force is not None:measure(0,size,force-base)
    def witness(x):
        free=iter(v-u0 for u0,v in zip(x,x[1:]))
        s=''
        gap=gap_free
        for j,(depth,after) in enumerate(slots):
            if j in cov:count=next(free)
            else:count,gap=gap,0
            assert count>=0
            s+='C'*count+('D' if after else 'Z')
        assert gap==0
        rec=record(s,w)
        assert rec[:3]==(d,y,u)
        if extra:assert all(rec[3][pair]==v for pair,v in extra.items())
        assert len(s)==base+x[-1]-x[0]
        return s
    high=witness(distances(edges,0))
    low=witness(distances(edges,size))
    return low,high

def check(s,w):
    n=s.count('D')
    d,y,u,ov=record(s,w)
    total,take,links=recover(n,w,d,y,u,ov)
    assert total==len(s)
    lo,hi=range_of(n,w,d,y,u)
    assert len(lo)<=total<=len(hi)
    extra={k:ov[k] for k in links}
    low,high=range_of(n,w,d,y,u,extra)
    assert len(low)==len(high)==total
    return [d,y,u,[[i,j,c] for (i,j),c in ov.items()],take,links,lo,hi]

def run():
    stats=Counter()
    dist=Counter()
    ex={}
    widths=[]
    with open('target/seams','w') as out:
        for name,i,s,L,_ in map(json.loads,open('target/games')):
            z=check(s,9)
            d,y,u,ov,take,links,lo,hi=z
            assert d==[s[:t].count('D') for t in L]
            nb=sum(j==i+1 for i,j,c in ov)
            width=len(hi)-len(lo)
            widths.append(width)
            stats.update(games=1,windows=len(y),non_digs=len(s)-100,raw=sum(y),gap=u,
                covered_all=u==0,naive_correct=sum(y)==len(s)-100,
                all_adjacent=nb,needed=len(links),selected=len(take),unique=width==0,
                left_tight=len(lo)==len(s),right_tight=len(hi)==len(s))
            dist[len(links)]+=1
            for k,v in [('width',width),('most',len(links)),('uncovered',u),('fewest',-len(links))]:
                if k not in ex or ex[k][0]<v:ex[k]=[v,name,i,len(lo),len(s),len(hi),len(y),len(links)]
            print(json.dumps([name,i,len(s),*z],separators=(',',':')),file=out)
    print(dict(stats))
    print('width min median max mean',min(widths),median(widths),max(widths),sum(widths)/len(widths))
    print('selected intersections',sorted(dist.items()))
    print(ex)
if __name__=='__main__':run()
