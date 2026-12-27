"""Sparse max and convolution. No budget arrays in the operator. Dense arrays only in checks."""
import json
from collections import Counter
from functools import lru_cache
from data import records
from digits import distinct,parts,generators,query,fill,dense,frontier
from branch import join,pareto,tuples

stats=Counter()

@lru_cache(None)
def combined(a,b,B):
    # A gain y at cost a and z at cost b starts at intercept y+z-a-b.
    # Make a list of subcosts dominating all pre-carry subset sums in digit order.
    counts=Counter((*parts(a,B),*parts(b,B)))
    D=distinct(B)
    states=[(0,0)]
    for i in range(len(D)-1,0,-1):
        unit=D[i]
        base=D[i-1]//unit
        new=[]
        for tail,carry in states:
            n=counts[unit]+carry
            assert n<2*base
            new.append((tail+min(n,base-1)*unit,0))
            if n>=base:new.append((tail+(n-base)*unit,1))
        states=new
    return tuple(t+(counts[B[0]]+q)*B[0] for t,q in states)

def compress(points,B):
    # A plateau at a smaller cost or implication by a larger one makes a point redundant.
    keep=[]
    for c,y in reversed(pareto(points)):
        if y>0 and y>query(keep,B,c):keep.append((c,y))
    return tuple(reversed(keep))

def zero(p):
    return p if any(y>=c for c,y in p) else ((0,0),)+p

def merge(A,C,B):
    points=[]
    for a,y in zero(A):
        for b,z in zero(C):
            for s in combined(a,b,B):
                if y+z+s>a+b:points.append((s,y+z+s-a-b))
    return compress(points,B)

def check(f,p,B):
    assert generators(dense(f,B[0]),B)==p and frontier(fill(p,B))==f

@lru_cache(None)
def solve(tree,B):
    cap,arms=tree
    opts=[(B[0],cap)]
    raw=[(0,0),*opts]
    if len(B)==1:
        assert arms in (0,1)
        opts.append((0,arms))
        raw.append((0,arms))
    elif not isinstance(arms,int):
        for arm in arms:
            p=()
            f=((0,0),)
            for j,child in enumerate(arm):
                q,g=solve(child,B[1:])
                if j:
                    sizes=[len(combined(a,b,B)) for a,y in zero(p) for b,z in zero(q)]
                    stats.update(joins=1,pareto_pairs=len(f)*len(g),sparse_pairs=len(sizes),
                                 after_carries=sum(sizes),smaller=sum(sizes)<len(f)*len(g),
                                 larger=sum(sizes)>len(f)*len(g))
                    new=merge(p,q,B)
                    naive=compress([(a+b,y+z) for a,y in zero(p) for b,z in zero(q)],B)
                    stats.update(naive_wrong=new!=naive)
                    p=new
                    f=join(f,g)
                    check(f,p,B)
                else:
                    p,f=q,g
                    check(f,p,B)
            opts.extend(p)
            raw.extend(f)
    p=compress(opts,B)
    f=pareto(raw)
    check(f,p,B)
    stats.update(nodes=1,sparse_output=len(p),pareto_output=len(f))
    return p,f

def test():
    # Independent enumeration of all submultiset sums, including zeros and repeated levels.
    levels=set()
    for (key,B,t,f),(k,b,tr) in zip(records(),map(json.loads,open('target/trees')),strict=True):
        assert key==tuple(k) and B==tuple(b)
        p,res=solve(tuples(tr),B)
        assert res==f and p==generators(dense(f,B[0]),B)
        levels.update(B[j:] for j in range(len(B)-1))
    cnt=0
    for B in sorted(levels):
        for a in range(B[0]+1):
            for b in range(1+min(B[0]-a,B[1])):
                s=1
                for u in (*parts(a,B),*parts(b,B)):s|=s<<u
                shadow=0
                for k in combined(a,b,B):
                    assert (s>>k)&1
                    m=1
                    for u in parts(k,B):m|=m<<u
                    shadow|=m
                assert shadow==s
                cnt+=1
    print(dict(stats))
    print('tested pre-carry sums',cnt,'distinct chains',len(levels))
if __name__=='__main__':test()
