"""Independent bottom-up enumeration of permitted (budget, timing) pairs by action menus."""
from functools import lru_cache
from itertools import combinations_with_replacement as comb
from collections import Counter
from realize import witness,replay,timing_extrema,possible_counts,even
from digits import valid

def convolve(u,v):
    c=[0]*(len(u)+len(v)-1)
    for i,x in enumerate(u):
        for j,y in enumerate(v):
            c[i+j]=max(c[i+j],x+y)
    return tuple(c)

@lru_cache(None)
def enumerate_pairs(B):
    n=B[0]
    if len(B)==1:return {((0,0),(0,0)),((0,1),(1,0)),((1,1),(1,1))}
    # Safe actions permit arbitrary combinations of one menu at each next outcome.
    kids=enumerate_pairs(B[1:])
    acc={((0,),(0,)*(len(B)))}
    for _ in range(n//B[1]):
        acc={(convolve(a,u),tuple(map(sum,zip(b,v)))) for a,b in acc for u,v in kids}
    actions={a+(b[0],)+b for a,b in acc}
    # Unsafe first move with optimal score i, padded by an always allowed zero option.
    actions.update((0,)*n+(i,i)+(0,)*len(B) for i in range(1,n+1))
    # All menus are joins. Check if all coordinates of the candidate can be attained
    # by actions dominated by the candidate. Bitsets indexed by action, per level/value.
    mask=[[0]*(n+1) for i in next(iter(actions))]
    for j,a in enumerate(sorted(actions)):
        for i,val in enumerate(a):mask[i][val]|=1<<j
    low=[x.copy() for x in mask]
    for row in low:
        for k in range(n):row[k+1]|=row[k]
    def menu(z):
        options=(1<<len(actions))-1
        for row,x in zip(low,z):options &= row[x]
        return all(row[x]&options for row,x in zip(mask,z))
    result=set()
    count=Counter()
    first={}
    for v in comb(range(n+1),n+1):
        count['curves']+=1
        allowed=valid(v,B)
        modes=witness(v,B)
        count['digit']+=allowed
        if allowed and modes is None:first.setdefault('digits_only',v)
        any_menu=0
        for s in comb(range(v[0],v[-1]+1),len(B)-1):
            t=(v[-1],)+s[::-1]+(v[0],)
            count['pairs']+=1
            exists=menu(v+t)
            if exists:
                any_menu+=1
                result.add((v,t))
            cert=witness(v,B,t) if modes is not None else None
            assert exists==(cert is not None),(B,v,t,exists,cert)
            if exists:assert replay(B,cert,t)==(v,t)
            if modes is not None:
                # Compare to testing the old sharp two-sided bounds after realizing V alone.
                if all(z<=v[k*b] for i,b in enumerate(B) for k,z in enumerate(even(t[i],b,n))) and all(t[i+1]>=max(g-c//b*b for c,g in enumerate(v)) for i,b in enumerate(B)):
                    count['envelope']+=1
                    if not exists:first.setdefault('incompatible',(v,t))
        assert bool(any_menu)==(modes is not None),(B,v,modes)
        if any_menu:assert possible_counts(*timing_extrema(v,B))==any_menu
        count['real']+=bool(any_menu)
    count['joint']=len(result)
    print(B,'actions',len(actions),dict(count),first,flush=True)
    return result

def chains(n):
    if n==1:yield (1,)
    for q in range(1,n):
        if n%q==0:
            for r in chains(q):yield (n,)+r
if __name__=='__main__':
    for n in range(2,9):
        for B in chains(n):enumerate_pairs(B)
    for B in [(1,1),(2,2,1),(4,2,2,1,1),(6,6,3,1)]:enumerate_pairs(B)
