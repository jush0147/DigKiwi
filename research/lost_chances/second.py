"""Drop height, spawn, input and movement constraints. Check all 23 conflicts."""
from validate import games,holes
from witness import placements
from functools import cache
import sys,json

def upper(o,L,D):
    H=holes(o)[:D+1]
    q=o['current']+''.join(o['next'])
    cap=o['rows'][o['garbage_rows']:]
    while cap and not cap[-1]:cap.pop()
    @cache
    def possible(a,h,t,d):
        if d==D+1:return True
        if t==L and d<D:return False
        if t>=L+2:return False
        forced=t-d>=(L-D if d<D else L-D+1)
        return any(possible(b,r,t+1,d+dig)
                   for p,r in sorted({(h,q[t]),(q[t],h)})
                   for dig in range(int(forced),2)
                   for b,_ in placements(a,H[d],p,dig))
    result=possible(tuple(cap),o['hold'],0,0)
    states=possible.cache_info().currsize
    possible.cache_clear()
    return result,states

if __name__=='__main__':
    rows=json.load(open(sys.argv[1]))['wideOnly']
    saved=[]
    for i,s,tr,end,data in games():
        for j,t,L,D,actual,loose in rows:
            if j!=i:continue
            o=tr[t]['observation']
            ok,states=upper(o,L,D)
            assert not ok and not loose
            saved.append(dict(i=i,t=t,L=L,D=D,states=states))
    assert len(saved)==len(rows)
    print(json.dumps(saved,indent=2))
