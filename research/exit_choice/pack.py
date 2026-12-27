"""Check the certificates without importing an optimization routine.
For the usual lower bound, a reader only needs pairwise disjoint sets.
"""
import json
from itertools import product
from functools import reduce
from operator import or_

def read(k):
    with open('target/'+k) as f:
        yield from map(json.loads,f)

def packing(rows,k):
    if k==0:return []
    if len(rows)<k:return None
    for i,(j,s) in enumerate(rows):
        result=packing([(l,q) for l,q in rows[i+1:] if s.isdisjoint(q)],k-1)
        if result is not None:return [j]+result

def hits(rows,k):
    if not rows:return True
    if not k:return False
    # Different exits that leave exactly the same obligations share a branch.
    residual={tuple(i for i,r in enumerate(rows) if e not in r) for e in min(rows,key=len)}
    return any(hits([rows[i] for i in z],k-1) for z in residual)

def check(x,t,fast,s):
    words=x['words']
    singleton={w:1<<i for i,w in enumerate(words)}
    buckets={q:sum(u for w,u in singleton.items() if w[0]==q) for q in sorted(set(w[0] for w in words))}
    rows=sorted(t[2],key=lambda row:len(row[1]))
    dist={}
    tree={}
    for ((a,b,e),prefix),path in rows:
        for w,u in singleton.items():
            if w.startswith(prefix) and (not fast or dist.setdefault(w,len(path))==len(path)):
                tree.setdefault(a,{}).setdefault(b,{}).setdefault(u,set()).add(e)

    def targets(keep):
        found=set()
        for bs in tree.values():
            outcomes=[sum(u for u,es in node.items() if keep is None or es&keep) for node in bs.values()]
            blocks=[{z&m for z in outcomes} for m in buckets.values()]
            found.update(reduce(or_,v) for v in product(*blocks))
        return {v for v in found if v and not any(v!=w and v&w==v for w in found)}

    def certify(goals,pair):
        keep,cuts=pair
        assert set(goals)<=targets(set(keep))
        sets=[]
        for goal,row,adversary in cuts:
            assert goal in goals and set(map(int,adversary))==set(tree)
            S=set()
            for a,bs in tree.items():
                q,challenge=adversary[str(a)]
                assert set(map(int,challenge))==set(bs)
                for b,node in bs.items():
                    u=challenge[str(b)]
                    assert u.bit_count()==1 and goal&buckets[q]&u
                    S.update(node.get(u,()))
            assert S==set(row) and S.intersection(keep)
            sets.append(S)
        witness=packing(list(enumerate(sets)),len(keep))
        if witness is None:
            assert not hits(sets,len(keep)-1)
        else:
            assert len(set.union(*(sets[j] for j in witness)))==sum(len(sets[j]) for j in witness)
        return witness

    chosen,parts,family=s
    goals={v[0] for v in parts}
    assert goals==targets(None)
    sizes={}
    for goal,keep,cuts,_,_ in parts:
        sizes[goal]=(-goal.bit_count(),len(keep))
        certify([goal],(keep,cuts))
    assert sizes[chosen]==min(sizes.values())
    return certify(goals,family)

if __name__=='__main__':
    xs=list(read('input'))
    ts=list(read('input.result'))
    total=0
    with open('target/packing','w') as f:
        for j,mode,s in read('proofs'):
            witness=check(xs[j],ts[j],mode,s)
            assert witness
            total+=1
            print(json.dumps(['H',j,mode,witness]),file=f)
        print('history families with disjoint lower bounds',total)
        selected={j:(x,s) for j,x,s,_ in read('selected')}
        for j,t in enumerate(read('v.result')):
            if j not in selected:continue
            x,s=selected[j]
            witness=check(x,t,False,s)
            print(json.dumps(['V',j,0,witness]),file=f)
            if witness:
                print(j,'pairwise disjoint necessary sets')
                for i in witness:print(i,s[2][1][i][1])
            else:print(j,'branch check excluding menus of size',len(s[2][0])-1)
