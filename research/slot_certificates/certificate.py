"""Evaluate the 64 timing sets from raw hits, with reveal order enforced.
Uses Python sets rather than move generation or value.py's reply masks."""
from collections import defaultdict,Counter
from itertools import combinations,zip_longest
import json,sys
from value import pay,normalized
ALL='IJLOSTZ'

def certify(u,v):
    assert u['id']==v['id'] and u['q']==ALL and len(u['holes'])==5
    print(u)
    # Per trigger, (x,q), first reply, slot: explicit set of r.
    moves=defaultdict(lambda:defaultdict(lambda:defaultdict(lambda:defaultdict(set))))
    witness={}
    for a,b,j,f,k,q,x,r,path in v['hits']:
        assert q in ALL and x!=int(u['holes'][-1]) and b==path[:path.index('!')+1]
        assert (r=='-')==(j==-1)
        for y in ALL.replace(q,'') if r=='-' else r:
            assert y!=q and y in ALL
            moves[a][x,q][b][j].add(y)
            witness[a,x,q,y,j]=a+path
    def weight(x):return 1 if x in (0,9) else 2
    den=42*sum(weight(x) for x in range(10) if x!=int(u['holes'][-1]))
    def score(t,js,oracle=False):
        s=0
        for (x,q),replies in t.items():
            options=[set().union(*(rs for j,rs in tab.items() if j in js or j<0)) for tab in replies.values()]
            s+=weight(x)*(len(set.union(*options)) if oracle else max(map(len,options)))
        return s
    def pretty(js):return ''.join(map(str,sorted(js))) or '-'
    values={}
    den2,e,byact=pay(u,dict(table=normalized(v)),list(range(64)))
    assert den2==den
    for n in range(7):
        for js in combinations(range(6),n):
            r={a:score(t,js) for a,t in moves.items()}
            val=max(r.values())
            i=sum(1<<j for j in js)
            assert e[i]==val and all(byact[k][i]==w for k,w in r.items())
            values[js]=val
    allslots=tuple(range(6))
    best=values[allslots]
    win=[a for a,t in moves.items() if score(t,allslots)==best]
    print('triggers',len(v['old']),'positive',len(moves),'witnesses',len(v['hits']),'den',den,'opt',best,'optimal',win)
    print('top full values',sorted(((score(t,allslots),a) for a,t in moves.items()),reverse=True)[:5])
    for n in range(7):
        z=max(w for js,w in values.items() if len(js)==n)
        print(n,z,[pretty(js) for js,w in values.items() if len(js)==n and w==z])
    for j in range(6):
        s=values[tuple(i for i in allslots if i!=j)]
        print('without',j,s,'lost',best-s)
    for a in win:
        t=moves[a]
        print('trigger',a,'if reply sees r',score(t,allslots,True))
        groups=defaultdict(list)
        for (x,q),replies in t.items():
            for r in ALL.replace(q,''):
                m={j for tab in replies.values() for j,rs in tab.items() if r in rs}
                if m and -1 not in m:groups[tuple(sorted(m))].append((x,q,r))
        minimal=[m for m in groups if not any(set(b)<set(m) for b in groups)]
        print('minimal supports after fixing trigger; unrestricted reply across r')
        for m in sorted(minimal):
            x,q,r=min(groups[m])
            print(pretty(m),len(groups[m]),'example',x,q,r,[(j,witness[a,x,q,r,j]) for j in m])
        if u['holes']=='24679':
            assert win==['llll!'] and best==496==score(t,allslots,True)
            assert set(minimal)=={(0,1),(2,),(3,),(4,),(5,)}
    print('all values, index is slot bitmask with slot 0 least significant')
    print(*e)
    return next(i for i in range(7) if any(len(j)==i and w==best for j,w in values.items()))

if __name__=='__main__':
    for a,v in zip_longest(map(json.loads,open(sys.argv[1])),map(json.loads,open(sys.argv[2]))):
        print('minimum',certify(a,v))
