"""Equal-weight objective with all 49 refill placements. U is seen only after z."""
from certificate import *
from generate import ALT
from slots import demand
from graph import archived
from exhibit import route_to_seam

PREFIX=(('S',127,15,4),('T',15,4))

def original(us):
    d={u:defaultdict(int) for u in us}
    n=0
    for tag,xy,prefix,results,_,_ in archived('hole_queries/evidence/found.xz'):
        if tag!='retain':continue
        n+=1
        for moves,ends in results:
            path=route_to_seam([103,7,4],moves)
            for u,final in ends:d[u][path]|=1<<int(xy)
    assert n==81
    return d

def five(d):
    # Every successful prefix must include the same first two moves.
    opts={xy:{p[:3]for p,m in d.items() if m>>xy&1}for xy in bits(union(d.values()))}
    forced={xy:o for xy,o in opts.items() if all(p[:2]==PREFIX for p in o)}
    choices=[]
    def visit(start):
        if len(choices)==5:return tuple(choices)
        for x in start:
            if all(not forced[y]&forced[x] for y in choices):
                choices.append(x)
                found=visit([k for k in start if k>x])
                if found:return found
                choices.pop()
    return visit(list(forced))

def solve(d,hold,b):
    if not d:return [0]*5,[]
    prob=Problem(d,(b,hold,ALT[4][2:],77),3)
    tree=trie(d)
    fs=[frontier(prob,m,None)for m in (1,2,3)]
    for cap,f in enumerate(fs,1):
        # Independent bottom-up requirement DP on the unmerged prefix tree.
        other=maximal(m for m,n in demand(tree,cap).items() if n<=2)
        assert tuple(f)==other
    assert tuple(fs[2])==unrestricted(d)
    top=[max(map(int.bit_count,f))for f in fs]
    top.extend((top[2],union(d.values()).bit_count()))
    plans=[]
    for cap,f in enumerate(fs,1):
        support,leaves=next(iter(f.items()))
        code,steps=controller(prob,0,cap,leaves)
        assert support.bit_count()==top[cap-1] and steps[code[()],0][0]==support
        for xy in bits(support):
            assert d[decode(prob,code,steps,xy)]>>xy&1
        plans.append([hex(support),[prob.leaves[j]for j in bits(leaves)]])
    return top,plans

def main():
    a,i,us,roots,cost=next(read('alt-compact'))
    assert len(roots)==49 and not cost['upper']
    old=original(us)
    rows=[]
    witnesses=[]
    for z,(p,h,b,rs) in enumerate(roots):
        scores={}
        for u,d in paths(rs,us).items():
            top,plans=solve(d,h,b)
            scores[u]=top
            if z==23:
                assert h=='S' and b==[103,7,4]
                keep=lambda q:{path:m for path,m in q.items()if path[:2]==PREFIX}
                assert keep(d)==keep(old[u])
                assert union(keep(d).values())==union(d.values())==union(old[u].values())
                before=max(m.bit_count()for m,n in demand(trie(old[u]),2).items()if n<=2)
                assert before==top[-1]
                assert not any(q[1][0]=='O'for q in d)
                core=five(d)
                assert bool(core)==(u!='O')
                print(u,'prefix leaves',len(keep(d)),'old/new leaves',len(old[u]),len(d),
                      'old M2',before,'new',top,'forced five',core)
            if z in (23,48):witnesses.append([z,u,plans])
        sums=list(map(sum,zip(*scores.values())))
        rows.append([z,p,h,b,sums,scores])
    save('uniform-table',rows)
    save('uniform-plans',witnesses)
    for j,label in enumerate(('M1','M2','M3','infinite','visible')):
        print(label,sorted(((r[4][j],r[0])for r in rows),reverse=True)[:5])
    for z in (23,48):print('candidate',*rows[z])
    assert rows[23][4][1:]==[187,197,197,197]
    assert rows[48][4][1:]==[193]*4
    assert all(r[4][-1]<193 for r in rows if r[0] not in (23,48))
    print('cost',cost)

if __name__=='__main__':
    main()
