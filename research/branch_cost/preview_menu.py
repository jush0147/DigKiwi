"""Minimal menus chosen after x,y but before q is available to the generator. All q per group."""
import json,lzma
from collections import defaultdict,Counter
from itertools import combinations
from data import records,expand,clock
from menu import solve,action_rows
from compile import build,T,value
from digits import dense

def cover(requirements):
    # Each row is a set of optimal legal first keys. A subset makes its superset redundant.
    need=[]
    for row in sorted({tuple(sorted(o)) for o in requirements},key=lambda t:(len(t),t)):
        assert row
        if not any(set(r).issubset(row) for r in need):
            need.append(row)
    masks=defaultdict(int)
    for k,r in enumerate(need):
        for h in r:masks[h]|=1<<k
    best=solve(masks)((1<<len(need))-1)
    assert all(not set(best).isdisjoint(r) for r in requirements)
    # Independently try every smaller cardinality using a different search order.
    keys=sorted(masks)
    for k in range(len(best)):
        assert not any(all(not set(t).isdisjoint(r) for r in need) for t in combinations(keys,k))
    return best,need

def run():
    wanted=defaultdict(dict)
    for (i,x,y,q),B,t,f in records():wanted[i][x,y,q]=B,f
    old={tuple(k):len(h) for k,h,_,_ in map(json.loads,open('target/menus'))}
    s=Counter()
    hist=Counter()
    examples={}
    source=map(json.loads,lzma.open('../old_deadline/evidence/counts.xz'))
    table=map(json.loads,lzma.open('../old_deadline/evidence/table.xz'))
    with open('target/signals','w') as out:
        for i,(a,(idx,res,data),z) in enumerate(zip(map(json.loads,open('target/roots')),source,table,strict=True)):
            if i not in wanted:continue
            assert idx==i
            b=clock(a,'11')
            m=len(a['holes'])-2
            raw={(x,y,q):t[b] for x,y,q,*t in data}
            groups=sorted({(x,y) for x,y,q in wanted[i]})
            targets=defaultdict(list)
            for x,y in groups:
                for q in a['q']:targets[x,q].append(y)
            last,live,r=expand(a,z,b,targets)
            safe={q:{h[0] for p,h in live if p==q and len(h)==1} for q in a['q']}
            for x,y in groups:
                goals=[]
                full=[]
                details=[]
                local=0
                for q in a['q']:
                    assert bool(safe[q])==(res[q]<=b)
                    key=x,y,q
                    t=raw.get(key)
                    needs=[]
                    if t:
                        ids={}
                        tree,labels=build(r[key],q,m,last,live,ids if safe[q] else None)
                        goal={h for h,c in labels.items()
                              if (c if isinstance(c,int) else sum(v[0] for v in c.values()))==t[0]}
                        assert goal and T(tree)[0]==t[0]
                        goals.append(goal)
                        needs.append(('max',goal))
                        if key in wanted[i]:
                            B,f=wanted[i][key]
                            assert t[-6]<t[0] and safe[q]
                            values=action_rows(tree,B,ids)
                            by_id={ids[h]:v for h,v in values.items()}
                            assert tuple(map(max,zip(*values.values())))==dense(f,B[0])
                            for c,yval in f:
                                ok=({h for h,j in ids.items() if by_id[j][c]==yval} if yval else safe[q])
                                needs.append((c,ok))
                            s['conflicts']+=1
                        elif safe[q]:
                            assert t[0]==t[-6]
                            ok={h for h,c in labels.items()
                                if not isinstance(c,int) and sum(v[-1] for v in c.values())==t[0]}
                            needs.append((0,ok))
                            s['joint']+=1
                        else:s['far_only']+=1
                    elif safe[q]:
                        needs.append((0,safe[q]))
                        s['old_only']+=1
                    else:s['empty']+=1
                    req=[h for c,h in needs]
                    minimum=len(cover(req)[0]) if req else 1
                    if key in wanted[i]:assert minimum==old[i,x,y,q]
                    local=max(local,minimum)
                    full.extend(req)
                    details.append([q,minimum,[[c,sorted(h)] for c,h in needs]])
                far,_=cover(goals)
                both,core=cover(full)
                n,k=len(far),len(both)
                assert k>=max(n,local)
                s.update(groups=1,q=len(a['q']),far=n,both=k,larger=k>n,
                         shared_extra=k>local,alone_one=local==1,one_to_many=local==1 and k>2,
                         many_q=len(a['q'])>1,many_q_both2=len(a['q'])>1 and k<=2)
                hist[n,local,k]+=1
                for name,zv in [('far',n),('both',k),('extra',k-n),('one',k if local==1 else 0)]:
                    if name not in examples or zv>examples[name][0]:
                        examples[name]=(zv,(i,x,y),a['q'],n,local,k,core)
                print(json.dumps([[i,x,y],far,both,details],separators=(',',':')),file=out)
            T.cache_clear()
            value.cache_clear()
    assert s['conflicts']==len(old)==17113
    print(dict(s))
    print('Y only, largest per q, all',sorted(hist.items()))
    for j,name in enumerate(('far','local','both')):
        dist=Counter()
        for t,count in hist.items():dist[t[j]]+=count
        print(name,sorted(dist.items()))
    for name,v in examples.items():print(name,v)
if __name__=='__main__':run()
