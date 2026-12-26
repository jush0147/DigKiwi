"""Which sequences can the previous nine still finish with one preparation? Safe geometry superset."""
from relaxed import choose,move,trim
from neighbours import a
import json
def possible(z=a):
    fixed=z['tape'][2:]+z['q']
    winners=set()
    def rec(hs,b,H,k):
        if len(hs)==5:
            winners.add(hs)
            return
        for p,r in choose(fixed[len(hs)+k],H):
            for h in (range(10) if hs else [int(z['holes'][0])]):
                if hs.endswith(str(h)):continue
                for new in move(b,h,p,True):
                    rec(hs+str(h),new,r,k)
            # Before picking the next hole, take the union over all h including a blocked floor.
            if not k:
                preps=set()
                for h in (range(10) if hs else [int(z['holes'][0])]):
                    if not hs.endswith(str(h)):preps.update(move(b,h,p,False))
                for new in preps:rec(hs,new,r,1)
    rec('',trim(z['actual']),z['carry'],0)
    return sorted(winners)
if __name__=='__main__':
    for h in possible():print(json.dumps(dict(a,holes=h),separators=(',',':')))
