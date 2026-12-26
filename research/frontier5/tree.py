"""Optimal adaptive binary query depth for one unknown five-clock ideal."""
from order5 import *
import json,sys
from pathlib import Path

I=list(ideals())
Q=[mask(i for i,u in enumerate(I) if u>>a&1) for a in P]
ALL=(1<<len(I))-1

@cache
def choose(s):
    if s.bit_count()==1:return (0,0,0)
    def key(a,z):
        d,n,_=choose(z)
        e,m,_=choose(s^z)
        return (1+max(d,e),s.bit_count()+n+m,a)
    return min(key(a,z) for a,v in enumerate(Q) if (z:=s&v) and z!=s)

def build(out):
    nodes=[]
    def emit(s):
        i=len(nodes)
        a=choose(s)[2]
        nodes.append(None)
        if a:
            b=emit(s&~Q[a])
            c=emit(s&Q[a])
            nodes[i]=(a,b,c,0)
        else:
            nodes[i]=(0,0,0,I[s.bit_length()-1])
        return i
    emit(ALL)
    depth=Counter()
    for u in I:
        i=0;seen=set()
        while (a:=nodes[i][0]):
            seen.add(a)
            i=nodes[i][1+(u>>a&1)]
        assert nodes[i][3]==u
        assert (set(frontier(u)+obstruction(u))-{0})<=seen
        depth[len(seen)]+=1
    # A second enumeration by antichains. Width <= 3 follows by exhausting
    # the size-four subsets, since a larger antichain contains a four-set.
    from itertools import combinations
    def independent(v):
        return all(not le(a,b) and not le(b,a) for a,b in combinations(v,2))
    assert not any(independent(v) for v in combinations(P,4))
    assert set(map(frontier,I))=={v for n in range(1,4) for v in combinations(P,n) if independent(v)}
    assert all(DOWN[a] in I and (DOWN[a]^(1<<a)) in I for a in range(1,32))
    assert list(a for a in P if RANK[a]==3)==[21]
    assert frontier(DOWN[21]^(1<<21))==(13,19,20)
    assert len(I)==118 and len(nodes)==235 and max(depth)==8
    def summary(group):
        return dict(count=len(group),width=Counter(len(frontier(u)) for u in group),
            projections=[len({u&k for u in group}) for k in TESTS[1:]],
            largest_box=max(Counter(envelope(u) for u in group).values()))
    result=dict(four=summary(I[:-1]),five=summary(I),tree_depths=depth,
                root=choose(ALL)[2],subproblems=choose.cache_info().currsize)
    assert I[-1]==2**32-1
    (out/'order.json').write_text(json.dumps(result,indent=2)+'\n')
    (out/'tree.txt').write_text(''.join('%d %d %d %d\n'%v for v in nodes))
    print(result)
if __name__=='__main__':build(Path(sys.argv[1]))
