"""Independent recurrence on selected routes, without constructing predicate trees."""
import json
import sys
from collections import Counter
from views import groups, trie, union

def trim(d):
    # Discard if a superset costs no more, even before all children are scanned.
    out={}
    for m in sorted(d,key=lambda s:(d[s],-s.bit_count(),s)):
        if not any(m & n == m for n in out):
            out[m]=d[m]
    return out

def demand(node,cap=None,root=True):
    if isinstance(node,int):
        return {node:1}
    partial={0:0}
    for child in node.values():
        arm=demand(child,cap,False)
        more=partial.copy()
        for a,u in partial.items():
            for b,v in arm.items():
                t=u+v
                if cap and t>2*cap:
                    continue
                c=a|b
                if c not in more or t<more[c]:
                    more[c]=t
        partial=trim(more)
    del partial[0]
    if root:
        return partial
    return trim({m:(t+1)//2 for m,t in partial.items()})

def count(options,limit):
    return max(m.bit_count() for m,c in options.items() if c<=limit)

def check(rec):
    assert rec
    return [hex(m) for m in sorted(rec, key=lambda m:(-m.bit_count(),m))]

def main(table):
    histogram=Counter()
    with open('target/'+table) as ref, open('target/slots-'+table,'w') as f:
        for (key,g,d),row in zip(groups(table),map(json.loads,ref),strict=True):
            assert list(key)==row[:4]
            v,k,r,one,forget,upfront,masks=row[5:12]
            # Nontrivial cases in the larger stress table.
            if table=='cases' and k[-1]==1:
                assert one==forget==v and r==1
                continue
            t=trie(d)
            costs=demand(t)
            assert costs[union(d.values())]==r
            assert check([m for m,c in costs.items() if c==1])==masks
            assert count(costs,2)==one
            assert count(demand(t,1),2)==forget
            cap=1
            if one>forget:
                # At depth j no binary transcript has more than 2**j values.
                while count(demand(t,cap),2)<one:
                    cap+=1
                    assert cap<=2**g
            histogram[cap]+=1
            print(*key,r,cap,*[count(costs,i) for i in range(1,r+1)],file=f)
    print(table,'min states for best one bit score',sorted(histogram.items()))

if __name__=='__main__':
    main(sys.argv[1])
