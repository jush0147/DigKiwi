"""Exhaustive check independent of motion, using labelled bag pieces."""
from itertools import permutations, combinations
from collections import defaultdict
import json

def play(r,w,swaps):
    out=[]
    for t,c in enumerate(w):
        if swaps>>t&1:
            c,r=r,c
        out.append(c)
    return ''.join(out),r

def test(m):
    # Bag labels are immaterial. Include a distinct outside reserve.
    s='IOTSZJL'[:m]
    words=list(map(''.join,permutations(s)))
    scripts=matches=0
    decisions=outcomes=tests=proper=equal=0
    for r in s+'*':
        by={}
        for w in words:
            final=defaultdict(set)
            for mask in range(1<<m):
                out,h=play(r,w,mask)
                final[h].add(out)
                decisions+=1
            outcomes+=sum(map(len,final.values()))
            if r=='*':assert final[r]=={w}
            by[w]=final
        for h in s:
            inverse=defaultdict(set)
            for w in words:
                for out in by[w][h]:inverse[out].add(w)
            for rest in permutations(s.replace(h,'')):
                v=''.join(rest)
                forced=r+v
                domain=inverse[forced]
                assert len(domain)==2**(m-1)
                last=v.index(r)if r in v else m-1
                for k in range(last+1):
                    out=v[:k]+r+v[k:]
                    got=inverse.pop(out)
                    assert len(got)==2**(m-1-k)
                    assert got=={w for w in domain if w.startswith(v[:k])}
                    matches+=len(got)
                    scripts+=1
                prev=None
                for j in range(m):
                    w=v[:j]+h+v[j:]
                    permissible=by[w][h]
                    assert play(r,w,(1<<(j+1))-1)==(forced,h)
                    if j==0:assert permissible=={forced}
                    if prev is not None:
                        assert prev<=permissible
                        proper+=int(prev<permissible)
                        equal+=int(prev==permissible)
                    # A streaming transformation must work even if no
                    # hidden piece beyond the current prefix can be read.
                    for t in range(m+1):
                        assert (h+w[:t].replace(h,''))[:t]==(h+v)[:t]
                    prev=permissible
                    tests+=1
            assert not inverse
    assert matches+len(words)==outcomes
    return dict(m=m,scripts=scripts,matches=matches,orders=len(words),decisions=decisions,outcomes=outcomes,
                lifts=tests,strict=proper,tied=equal)

if __name__=='__main__':print(json.dumps([test(m)for m in range(1,8)],indent=2))
