"""Exact finite order on five-clock schedules, with up to five public holes."""
from collections import Counter
from functools import cache

N=32
P=range(N)
def counts(a):
    return tuple((a>>k).bit_count() for k in range(4,-1,-1))
C=list(map(counts,P))
def mask(items):
    return sum(1<<a for a in items)
def members(u):
    return [a for a in P if u>>a&1]
def subset(u,v):
    return u&~v==0
def le(a,b):
    return all(x<=y for x,y in zip(C[a],C[b]))
DOWN=[mask(a for a in P if le(a,b)) for b in P]
RANK=[(a&~(a<<1)).bit_count() for a in P]
TESTS=[mask(a for a in P if RANK[a]<=r) for r in range(4)]
@cache
def frontier(u):
    return tuple(a for a in members(u) if all(a==b or not le(a,b) for b in members(u)))
@cache
def envelope(u):
    return C.index(tuple(map(max,zip(*(C[a] for a in members(u))))))
@cache
def obstruction(u):
    return tuple(a for a in P if not u>>a&1 and subset(DOWN[a]^(1<<a),u))
def ideals(u=1,a=1):
    if a==N:
        yield u
        return
    yield from ideals(u,a+1)
    if subset(DOWN[a]^(1<<a),u):
        yield from ideals(u|1<<a,a+1)

def decode(line):
    info,*records=line.split(' | ')
    lo,hi=map(int,info.split())
    assert lo&1 and subset(lo,hi)
    for v in lo,hi:
        assert all(subset(DOWN[a],v) for a in members(v))
    paths={}
    for rec in records:
        a,*path=rec.split()
        assert 1<=len(path)<=5 and path[-1].endswith(',-1')
        assert sum(1<<(4-j) for j,tok in enumerate(path) if tok.endswith(',-1'))==int(a)
        paths[int(a)]=path
    assert tuple(sorted(paths))==tuple(a for a in frontier(lo) if a)
    return lo,hi,paths

if __name__=='__main__':
    I=list(ideals())
    print(len(I),Counter(map(RANK.__getitem__,P)))
    print(Counter(len(frontier(i)) for i in I))
    for r in range(4):
        v=Counter(i&TESTS[r] for i in I)
        print(r,len(v),Counter(v.values()))
    assert [a for a in P if RANK[a]==3]==[21]
    assert frontier(DOWN[21]^(1<<21))==(13,19,20)
