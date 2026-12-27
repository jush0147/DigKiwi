"""Independent small event stream and query-subset enumeration. Game tests are separate."""
import json
from collections import defaultdict,Counter
from itertools import product,combinations
from seam import geometry,range_of,record,chain
from online import Stream

def direct(s,w,n):
    g=w
    starts=[0]
    ends=[]
    d=[0]
    done=0
    for j,v in enumerate(s,1):
        if v=='D':
            done+=1
            g=min(n-done,max(1,g-1))
            if done>=w and done-w in d:ends.append(j)
        if v=='Z' and g<w:
            g=min(w,n-done)
            if g==w:
                d.append(done)
                starts.append(j)
    assert len(ends)==len(starts)
    counts=[sum(v!='D' for v in s[t:u]) for t,u in zip(starts,ends)]
    outside=sum(v!='D' and all(not t<=i<u for t,u in zip(starts,ends)) for i,v in enumerate(s))
    return tuple(d),tuple(counts),outside

def streams(n,h):
    for k in range(h+1):
        for places in combinations(range(n+k-1),k):
            for letters in product('CZ',repeat=k):
                z=['D']*(n+k)
                for j,x in zip(places,letters):z[j]=x
                yield ''.join(z)

def subset_check(n,w,d):
    slots,covered,spans=geometry(n,w,d)
    # Make every optional slot, even pre-Z, positive. Search every smaller query set
    # on this one common instance. The lower bound thus also covers adaptive choices.
    s=''.join('CD' if k else 'CZ' for j,k in slots)
    x,y,u,o=record(s,w)
    assert d==x
    c=chain(d,w)
    links=[(i,j) for i,j in zip(c,c[1:]) if (i,j) in o]
    z=range_of(n,w,d,y,u,{e:o[e] for e in links})
    assert len(z[0])==len(z[1])
    num=0
    for k in range(len(links)):
        for subset in combinations(o,k):
            a,b=range_of(n,w,d,y,u,{e:o[e] for e in subset})
            assert len(a)<len(b)
            num+=1
    return num

def run():
    h=4
    total=Counter()
    for n in range(2,9):
        t=Counter()
        for w in range(2,n+1):
            groups=defaultdict(set)
            for s in streams(n,h):
                spec=direct(s,w,n)
                d,y,u,ov=record(s,w)
                assert spec==(tuple(d),tuple(y),u)
                sim=Stream(n,w)
                for c in s:sim.consume(c)
                assert [r[0] for r in sim.rows if r[0]!=None]==chain(d,w)
                groups[spec].add(len(s))
                t.update(streams=1)
            for (x,y,u),actual in groups.items():
                a,b=range_of(n,w,list(x),list(y),u)
                assert actual==set(range(len(a),min(n+h,len(b))+1))
                t.update(observations=1)
            for mask in product([0,1],repeat=n-w):
                d=[0]+[j+1 for j,v in enumerate(mask) if v]
                t.update(grids=1,shorter=subset_check(n,w,d))
        print(n,dict(t))
        total.update(t)
    print('total',dict(total))
if __name__=='__main__':run()
