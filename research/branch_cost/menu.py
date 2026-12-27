"""Exact minimum cover of all budgets by actual first responses."""
from collections import Counter
import json
from functools import lru_cache
from data import records
from digits import generators,dense,frontier,query,valid
from branch import cuts,join,tuples

def solve(cover):
    @lru_cache(None)
    def opt(bits):
        if not bits:return ()
        b=bits&-bits
        return min(((a,)+opt(bits&~mask) for a,mask in cover.items() if mask&b),
                   key=lambda t:(len(t),t))
    return opt

def action_rows(tree,B,indices):
    N=B[0]
    score,arms=tree
    rows={}
    seen=set()
    for name,i in sorted(indices.items()):
        if i in seen:continue
        seen.add(i)
        if i==-1:
            rows[name]=(-1,)*N+(score,)
        elif i==-2:
            rows[name]=(0,)*(N+1)
        else:
            partial=((0,0),)
            for child in arms[i]:
                partial=join(partial,cuts(child,B[1:],len(B)-2)[0])
            rows[name]=dense(partial,N)
            assert valid(rows[name],B)
    return rows

def run():
    dist=Counter()
    counts=Counter()
    examples={}
    with open('target/menus','w') as out:
        for (key,B,t,f),(k,b,dt),(l,labels) in zip(records(),map(json.loads,open('target/trees')),
                                                  map(json.loads,open('target/actions')),strict=True):
            assert tuple(k)==tuple(l)==key and tuple(b)==B
            tree=tuples(dt)
            rows=action_rows(tree,B,labels)
            N=B[0]
            v=dense(f,N)
            assert tuple(map(max,zip(*rows.values())))==v
            p=generators(v,B)
            # Even when V(0)=0 and the only generator has cost N we need a safe first move.
            req=sorted(set(p+((0,v[0]),)))
            masks={a:sum(1<<j for j,(c,y) in enumerate(req) if r[c]==y)
                   for a,r in rows.items()}
            full=(1<<len(req))-1
            keep=solve(masks)(full)
            assert tuple(map(max,zip(*(rows[a] for a in keep))))==v
            sources=[next(a for a in keep if rows[a][c]==y) for c,y in req]
            for c in range(N+1):
                h=max(range(len(req)),key=lambda j:query((req[j],),B,c))
                assert rows[sources[h]][c]==v[c]
            z=f[-1][0]
            near=[a for a,r in rows.items() if r[0]==v[0]]
            far=[a for a,r in rows.items() if r[z]==v[-1]]
            gap=max(v[c]-max(rows[a][c] for a in near+far) for c in range(N+1))
            shared=bool(set(near)&set(far))
            both=any((masks[a]|masks[d])==full for a in near for d in far)
            dist[len(keep)]+=1
            counts.update(conditions=1,shared=shared,shared_misses=shared and len(keep)>1,
                          endpoint_pair=both,endpoint_union_misses=gap>0,
                          stored=len(keep),budgets=N+1)
            for name,val in [('largest',len(keep)),('gap',gap),('same endpoints',len(keep) if shared else 0)]:
                if val and (name not in examples or val>examples[name][0]):
                    examples[name]=val,key,B,t,f,keep,{a:frontier(r) for a,r in rows.items()}
            print(json.dumps([key,keep,list(zip(req,sources)),gap],separators=(',',':')),file=out)
    print(dict(counts),sorted(dist.items()))
    for name,case in examples.items():print(name,case)
if __name__=='__main__':run()
