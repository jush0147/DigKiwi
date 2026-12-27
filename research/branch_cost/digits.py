"""Budgets in the mixed radix of the observation tree. Arrays are indexed by failure budget."""
from functools import lru_cache

def frontier(v):
    return tuple((k,x) for k,x in enumerate(v) if k==0 or x>v[k-1])

def dense(pairs,N):
    v=[0]*(N+1)
    for k,g in pairs:v[k]=max(v[k],g)
    for k in range(1,N+1):v[k]=max(v[k],v[k-1])
    return tuple(v)

def distinct(B):
    assert B[-1]==1 and all(x%y==0 for x,y in zip(B,B[1:]))
    return tuple(dict.fromkeys(B))

def parts(n,B):
    """Largest first, multiplicities before carry bounded by the radices."""
    for b in distinct(B):
        k,n=divmod(n,b)
        yield from (b,)*k

@lru_cache(None)
def edges(B):
    N=B[0]
    down=[tuple(sorted(set(parts(c,B)))) for c in range(N+1)]
    up=[[] for _ in down]
    for c,row in enumerate(down):
        for b in row:up[c-b].append(b)
    return down,up

def valid(v,B):
    down,_=edges(B)
    return (len(v)==B[0]+1 and 0<=v[0] and v[-1]<=B[0]
            and all(x<=y for x,y in zip(v,v[1:]))
            and all(v[c]-v[c-b]<=b for c in range(1,len(v)) for b in down[c]))

def generators(v,B):
    _,up=edges(B)
    return tuple((c,x) for c,x in frontier(v)
                 if x and all(v[c+b]<x+b for b in up[c]))

def fill(points,B):
    # First all equal-deficit implications (reverse digit order), then monotonicity.
    N=B[0]
    v=[0]*(N+1)
    for c,x in points:v[c]=max(v[c],x)
    down,_=edges(B)
    for c in range(N,0,-1):
        if not v[c]:continue
        for b in down[c]:
            if v[c]-b>v[c-b]:v[c-b]=v[c]-b
    return dense(enumerate(v),N)

def query(points,B,c):
    # Single budget; no dense expansion. A zero-valued option is always available.
    value=0
    for cost,y in points:
        if y<=value:continue
        if cost<=c:
            value=y
            continue
        gap=c
        for b in parts(cost,B):
            if b<=gap:gap-=b
        value=max(value,y-cost+c-gap)
    return value

def demand(points,B,v):
    """Smallest subcost that covers the required gain; complement a maximal unused subcost."""
    if not v:return 0
    ans=B[0]+1
    for cost,y in points:
        if y<v:continue
        spare=y-v
        keep=cost
        for b in parts(cost,B):
            if b<=spare:
                spare-=b
                keep-=b
        ans=min(ans,keep)
    return ans
