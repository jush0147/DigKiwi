"""Necessary and sufficient finite certificates for joint timing and failure curves."""
from collections import Counter
from functools import lru_cache
import json
from digits import dense,valid,generators,parts

@lru_cache(50000)
def profile(B,c,g,v):
    """Find one mode for a generator. Earliest aligned level per size, balanced per size."""
    j=max(0,g-c)
    groups=[]
    for b,k in Counter(parts(c,B)).items():
        lo=max(k*(g-v[c-b]),g-v[c-k*b])
        hi=min(k*min(b,v[b]-j),v[k*b]-j)
        if hi<lo:return None
        groups.append((b,k,lo,hi))
    tail=[(0,0)]
    for b,k,lo,hi in reversed(groups):
        a,z=tail[-1]
        tail.append((a+lo,z+hi))
    def visit(i,left,table):
        if i==len(groups):return () if left==0 else None
        b,k,low,high=groups[i]
        a,z=tail[len(groups)-i-1]
        for total in range(min(high,left-a),max(low,left-z)-1,-1):
            d,r=divmod(total,k)
            nxt=list(table)
            for take in range(1,k+1):
                add=d*take+min(take,r)
                for cost,y in table:
                    if y+add>v[cost+take*b]:break
                    nxt.append((cost+take*b,y+add))
                else:continue
                break
            else:
                t=visit(i+1,left-total,nxt)
                if t is not None:return ((b,k,total),)+t
        return None
    answer=visit(0,g-j,[(0,j)])
    if answer is not None:return j,answer

@lru_cache(10000)
def even(y,b,N):
    d,r=divmod(y,N//b)
    return tuple(min(k,r)+d*k for k in range(N//b+1))

def timing(v,B,T):
    if (len(T)!=len(B)+1 or T[0]!=v[-1] or T[-1]!=v[0]
        or any(x<y for x,y in zip(T,T[1:]))):return False
    if any(t<v[b-1] for t,b in zip(T[1:],B)):return False
    return all(g<=v[k*b] for i,b in enumerate(B) for k,g in enumerate(even(T[i],b,B[0])))

def witness(v,B,T=None):
    if not valid(v,B) or (T and not timing(v,B,T)):return None
    modes=[]
    for c,g in generators(v,B):
        h=profile(B,c,g,v)
        if h is None:return None
        modes.append((c,g,*h))
    return modes

def replay(B,modes,T=None):
    # Direct simulation of all subset rewards (not using the optimized feasibility test).
    N=B[0]
    V=[0]*(N+1)
    A=[0]*(len(B)+1)
    def one(j,blocks):
        start=0
        t=[j]*len(A)
        points={0:j}
        for depth,b,g in blocks:
            assert B[depth]==b and start%b==0 and 0<=g<=b
            start+=b
            for i in range(depth+1):t[i]+=g
            for c,x in sorted(points.items(),reverse=True):points[c+b]=max(points.get(c+b,0),g+x)
        assert j+start<=N
        for i,x in enumerate(t):A[i]=max(A[i],x)
        for c,g in points.items():V[c]=max(V[c],g)
        return start,t[0]
    for c,g,j,groups in modes:
        outputs=[]
        for b,k,u in groups:
            outputs.extend((B.index(b),b,u//k+int(h<u%k)) for h in range(k))
        assert one(j,outputs)==(c,g)
    if T:
        for i,b in enumerate(B):
            n=N//b
            one(0,[(i,b,T[i]//n+int(h<T[i]%n)) for h in range(n)])
        one(T[-1],[])
    return dense(enumerate(V),N),tuple(A)

def timing_extrema(v,B):
    lo=(v[-1],)+tuple(v[b-1] for b in B)
    def high(b):
        l,r=0,B[0]+1
        while r-l>1:
            y=(l+r)//2
            if all(z<=v[k*b] for k,z in enumerate(even(y,b,B[0]))):l=y
            else:r=y
        return l
    hi=tuple(high(b) for b in B)+(v[0],)
    assert timing(v,B,lo) and timing(v,B,hi)
    return lo,hi

def possible_counts(lo,hi):
    d={lo[0]:1}
    for x,y in zip(lo[1:-1],hi[1:-1]):
        start=sum(d.values())
        row={}
        for j in range(min(min(d),x),y+1):
            if j>=x:row[j]=start
            start-=d.get(j,0)
        d=row
    return sum(d.values())

if __name__=='__main__':
    from data import records
    s=Counter()
    largest=(0,)
    with open('target/modes','w') as out:
        for key,B,T,f in records():
            v=dense(f,B[0])
            modes=witness(v,B,T)
            assert modes is not None,key
            assert replay(B,modes,T)==(v,T),key
            lo,hi=timing_extrema(v,B)
            assert replay(B,modes)==(v,lo)
            assert all(a<=b<=c for a,b,c in zip(lo,T,hi))
            n=possible_counts(lo,hi)
            s.update(forced=n==1,actual_min=T==lo,actual_max=T==hi,options=n)
            if n>largest[0]:largest=n,key,B,T,lo,hi

            s.update(rows=1,modes=len(modes),blocks=sum(k for _,_,_,row in modes for _,k,_ in row))
            print(json.dumps([key,T,modes,lo,hi,n],separators=(',',':')),file=out)
    print(dict(s))
    print(largest)
