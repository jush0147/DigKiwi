"""Verify every clique and rule out the specified number of tables using only those cuts."""
from model import *

def verify(q,r):
    with open(f'target/cuts{q}') as f:
        order=list(map(int,next(f).split()))
        n=len(order)
        assert len(set(order))==n
        forbidden=[[] for _ in order]
        for line in f:
            z,*clique=map(int,line.split())
            assert 0<z<1<<n and len(set(clique))==len(clique)==q+1
            mask=sum(1<<k for k in clique)
            assert mask&ALL==mask
            # For every two distinct points, at least one selected root
            # has no maximal face containing both. Ignore forbidden x via F.
            for k in clique:
                together=mask
                for j in bits(z):
                    together&=union(v for v in F[order[j]] if v>>k&1)
                    if together==1<<k:break
                assert together==1<<k
            forbidden[z.bit_length()-1].append(z)
    calls=0
    @cache
    def fails(j,m):
        return any(m&z==z for z in forbidden[j])
    def visit(j,groups):
        nonlocal calls
        calls+=1
        if j==n:return True
        for slot in range(min(len(groups)+1,r)):
            z=(groups[slot] if slot<len(groups) else 0)|(1<<j)
            if fails(j,z):continue
            if visit(j+1,groups[:slot]+(z,)+groups[slot+1:]):return True
        return False
    assert not visit(0,())
    print('labels',q,'roots',n,'cuts',sum(map(len,forbidden)),'nodes',calls,'tables >=',r+1)

if __name__=='__main__':
    verify(12,6)
    verify(16,4)
