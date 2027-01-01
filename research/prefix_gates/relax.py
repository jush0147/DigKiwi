"""Order-specific upper search for the third-lock conflict. No movement limits."""
from verify_keys import holes,TYPES
from collections import Counter
from witness import placements
from report import stream
from functools import cache
import json
o=list(stream('wide'))[47][171]['observation']
H=holes(o)
cap=o['rows'][o['garbage_rows']:]
while cap and not cap[-1]:cap.pop()

def check(word):
    q=o['current']+''.join(o['next'])+word
    goal=q.index('O')
    assert goal>=6 and o['hold']!='O'
    @cache
    def ways(a,t,d,r):
        if t==10:
            assert d==8 and r=='O'
            return sum(1 for _ in placements(a,H[d],q[10],1))
        return sum(ways(*child[:4]) for child in children(a,t,d,r))
    def children(a,t,d,r):
        c=q[t]
        choices={(r,c)} if t==goal else {(c,r)} if t>goal else {(r,c),(c,r)}
        for p,h in sorted(choices):
            for dig in range(int(t-d==2),1+int(d<8)):
                for b,move in placements(a,H[d],p,dig):
                    yield b,t+1,d+dig,h,move
    out=Counter()
    def descend(a,t,d,r,stem):
        if t==3:
            n=ways(a,t,d,r)
            if n:out[stem]+=n
            return
        for b,k,z,h,move in children(a,t,d,r):
            p,rot,x,y=move
            descend(b,k,z,h,stem+(f'{TYPES[p]} {rot} {x} {y}',))
    descend(tuple(cap),0,0,o['hold'],())
    return {' / '.join(x):n for x,n in sorted(out.items())}

if __name__=='__main__':
    a,b,c=[check(s)for s in ('ITOZI','ITZOT','ITZOS')]
    assert a and b and c and set(a).isdisjoint(set(b)|set(c))
    print(json.dumps(dict(ITOZI=a,ITZOT=b,ITZOS=c),indent=2))
