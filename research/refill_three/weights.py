"""Find an exact max/min weight threshold, keeping U uniform and unknown at z."""
from certificate import *

def main():
    a,i,us,roots,cost=next(read('compact'))
    freq=[]
    for z,(piece,hold,b,rs) in enumerate(roots):
        row=paths(rs,us)
        freq.append([sum(union(d.values())>>xy&1 for d in row.values()) for xy in range(100)])
    diff=[x-y for x,y in zip(freq[39],freq[33])]
    assert sum(diff)==-83 and sum(max(x,0)for x in diff)==24
    hot=sum(1<<j for j,x in enumerate(diff) if x>=0 and freq[39][j]>0)
    print('positive',[(j,x)for j,x in enumerate(diff)if x>0])
    print('weight R',list(bits(hot)))
    lines=[]
    for z,(piece,hold,b,rs) in enumerate(roots):
        curve=[{(0,0)} for _ in range(2)]
        for u,d in paths(rs,us).items():
            if not d: continue
            p=Problem(d,(b,hold,SOURCE[4][2:],77),3)
            f=tuple(frontier(p,2,None))
            g=unrestricted(d)
            assert (f!=g)==(z==39 and u in GOOD)
            if z in (33,39):
                assert g==(union(d.values()),)
            for j,sets in enumerate((f,g)):
                opts={((m&~hot).bit_count(),(m&hot).bit_count())for m in sets}
                s={(a+x,b+y) for a,b in curve[j]for x,y in opts}
                curve[j]={(x,y) for x,y in s if not any((a>x and b>=y)or(a>=x and b>y)for a,b in s)}
        lines.append([sorted(c) for c in curve])
    save('lines',lines)
    for z in (33,39):
        print(z,lines[z])
    for low,hi in ((1,1),(24,107),(1,5),(0,1)):
        for j in (0,1):
            score=sorted([(max(x*low+y*hi for x,y in c[j]),z)for z,c in enumerate(lines)],reverse=True)
            print('light',low,'heavy',hi,('M2','inf')[j],score[:3])
if __name__=='__main__':
    main()
