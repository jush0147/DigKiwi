"""Finite exact comparisons and witnesses. Only the current U is known at a root."""
import sys
import json
import itertools
from collections import defaultdict
sys.path[:0]=['../refill_machine','../hole_queries']
from graph import bits,union,maximal
from pack import Problem
from families import frontier,unrestricted
from machine import controller,decode
from cuts import trie,menus
from native import read,save
from generate import SOURCE,INDEX

CORE=(45,46,57,71,87)
MASK=sum(1<<x for x in CORE)
GOOD='LTZ'
ST=(('S',127,15,1),('T',15,1))

def paths(routes,us):
    d={u:defaultdict(int) for u in us}
    for r,at,rows in routes:
        path=tuple((p,*v) for p,v in r[:3+int(at<3)])
        for xy,m in rows:
            for j in bits(m):
                d[us[j]][path]|=1<<xy
    return {u:dict(row) for u,row in d.items()}

def score(m):
    return [m.bit_count(),(m&MASK).bit_count(),m.bit_count()+28*(m&MASK).bit_count()]

def best(f):
    return [max(v) for v in zip(*map(score,f))] if f else [0,0,0]

def inspect(d,u,prob,sets):
    if u not in GOOD:return
    print('U',u,'successful old routes',len(d))
    forced={}
    for xy in CORE:
        routes=[p for p,m in d.items() if m>>xy&1]
        assert routes and all(p[:2]==ST for p in routes)
        forced[xy]=set(p[2] for p in routes)
        print('required',xy,'old routes',len(routes),'third',sorted(forced[xy]))
    assert all(not a&b for a,b in itertools.combinations(forced.values(),2))
    assert all(not (m&MASK)==MASK for m in sets[1])
    assert next(iter(sets[2]))==union(d.values()) and len(sets[2])==1
    # Check a 3-state witness on the coarsest quotient too.
    selected=next(iter(sets[2].values()))
    if prob.conflict(selected,prob.codes[-1],3):
        selected=frontier(prob,3,prob.codes[-1])[union(d.values())]
    code,steps=controller(prob,4,3,selected)
    assert steps[code[()],0][0]==union(d.values())
    for xy in bits(union(d.values())):
        assert d[decode(prob,code,steps,xy)]>>xy&1
    print('type controller slots',max(s for v,s in steps)+1)
    return [u,[[list(p) for p in prob.leaves[j]] for j in bits(selected)]]

def main():
    a,i,us,roots,cost=next(read('compact'))
    assert (a,i,us)==(SOURCE[0],SOURCE[1],SOURCE[-1])
    assert len(roots)==66 and not cost['upper']
    table={}
    solutions=[]
    for z,(piece,hold,b,rs) in enumerate(roots):
        rows=table[z]={}
        for u,d in paths(rs,us).items():
            if not d:
                rows[u]=[[0]*3 for _ in range(5)]
                continue
            prob=Problem(d,(b,hold,SOURCE[4][2:],77),3)
            families=[frontier(prob,m,None)for m in (1,2,3)]
            inf=unrestricted(d)
            full=union(d.values())
            for M,f in enumerate(families,1):
                for support,leaf_mask in f.items():
                    code,steps=controller(prob,0,M,leaf_mask)
                    assert steps[code[()],0][0]==support
                    for xy in bits(support):
                        assert d[decode(prob,code,steps,xy)]>>xy&1
            assert tuple(families[2])==inf
            rows[u]=[best(f)for f in families+[inf,[full]]]
            if z==INDEX:
                print('z',z,u,'path scores',[v[0] for v in rows[u]],'core',[v[1]for v in rows[u]])
                result=inspect(d,u,prob,families)
                if result:solutions.append(result)
    save('table',[[z,*roots[z][:3],rows]for z,rows in table.items()])
    save('solutions',solutions)
    for u in GOOD:
        assert [z for z,rows in table.items()if rows[u][-1][1]==5]==[INDEX]
    for metric,name in enumerate(('all','five','weighted')):
        for M in range(5):
            scores=[(sum(v[M][metric]for v in rows.values()),z)for z,rows in table.items()]
            print(name,('M1','M2','M3','infinite','visible')[M],sorted(scores,reverse=True)[:3])
    print('compact',cost)

if __name__=='__main__':
    main()
