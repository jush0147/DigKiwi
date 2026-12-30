"""Static necessity for two heights of a fixed non-dig lock.

For each pair of deletion masks solve bit equalities by least fixed point.
A model is a cap segment. The lower landing gets support for free.
"""
from columns import forms,Counter,combinations,json
FULL=1023

def consistent(f,k,lower,upper):
    h=len(f)
    n=h+k
    F=f+[0]*k
    G=[0]*k+f
    a=[i for i in range(n)if i not in lower]
    b=[i for i in range(n)if i not in upper]
    forced=[0]*n
    prohibited=[x|y for x,y in zip(F,G)]
    for i in lower:forced[i]|=F[i]^FULL
    for i in upper:forced[i]|=G[i]^FULL
    links=[]
    for i,j in zip(a,b,strict=True):
        forced[i]|=G[j]&~F[i]
        forced[j]|=F[i]&~G[j]
        links.append((i,j,FULL^(F[i]|G[j])))

    def close(s):
        while True:
            prev=s.copy()
            for i,j,mask in links:
                s[i]|=s[j]&mask
                s[j]|=s[i]&mask
            if s==prev:break
        if any(x&z or x==FULL for x,z in zip(s,prohibited)):return False
        if any((s[i]|F[i])==FULL for i in a):return False
        assert [s[i]|F[i]for i in a]==[s[i]|G[i]for i in b]
        return True

    if not close(forced):return False
    for i in range(k,n):
        for x in range(10):
            if not G[i]>>x&1:continue
            add=forced.copy()
            add[i-1]|=1<<x
            if close(add):return True
    return False

def solve():
    stats=Counter()
    feasible=Counter()
    for (p,r,x),f in forms(10):
        h=len(f)
        for k in range(1,21-h):
            stats['height_pairs']+=1
            found=False
            for c in range(1,h+1):
                for lower in combinations(range(h),c):
                    for upper in combinations(range(k,k+h),c):
                        stats['mask_pairs']+=1
                        if not consistent(f,k,lower,upper):continue
                        stats['satisfiable']+=1
                        assert c==h and k%h==0 and p not in 'IO'
                        assert not found
                        found=True
                        feasible[p+str(r)]+=1
            assert found==(p not in 'IO'and k%h==0)
    print(json.dumps(dict(stats=stats,feasible=feasible),indent=2))
if __name__=='__main__':solve()
