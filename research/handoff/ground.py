"""Unrestricted geometry. Each child comes from a supported shape fitting the exact rows."""
from end import *
def geometry(x,budget=2):
    @lru_cache(None)
    def visit(b,h,d,n):
        assert d<x['left']
        out=set()
        for p,v in choose(x['tape'][n],h):
            for dig in [True,False]:
                if not dig and n-d==budget:continue
                for a in move(b,int(x['holes'][d]),p,dig):
                    j=d+dig
                    if dig and j==x['cross']:out.add((n-d,budget+1))
                    if j==x['left']:
                        out.add((n-d if j==x['cross'] else -1,n-d))
                    else:
                        for t,e in visit(a,v,j,n+1):
                            out.add((n-d if dig and j==x['cross'] else t,e))
        return out
    ans=visit(trim(x['b']),x['hold'],0,0)
    assert all(i>=0 for i,j in ans)
    return [min([j for t,j in ans if t==i],default=budget+2) for i in range(budget+1)],visit.cache_info().currsize

def check():
    n=collections.Counter()
    with open('target/ground','w') as f:
        for i,s,x,p in read('end'):
            a,r,v,diff=classify(x,p)
            result,nodes=geometry(x)
            actual=[r[j] if p[j][0] else 4 for j in range(3)]
            assert all(u<=w for u,w in zip(result,actual))
            n.update(rows=1,states=nodes,equal=result==actual,conflict=diff)
            if diff:
                print(i,s,result,actual)
                n.update(confirm=result[a]>v)
            dump(f,[i,s,result,actual,nodes])
    print(dict(n))
if __name__=='__main__':check()
