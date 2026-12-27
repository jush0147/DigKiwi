"""Replay all optimal sets. Certify tight menu counts for the nontrivial cases."""
from menus import *
from dual import certify
from replay import pad

def pilot(F,B,target,allowed):
    # Returns a first action and a complete on-demand second action rule.
    for a,cs in sorted(F.items()):
        rows=[]
        for q,m in B.items():
            need=m&target
            if not need:continue
            for b,c in sorted(cs.items()):
                if union(v for e,v in c.items() if e in allowed)&need!=need:continue
                for bit in bits(need):
                    e=min(e for e,v in c.items() if e in allowed and v&bit)
                    rows.append([bit.bit_length()-1,[a,b,e]])
                break
            else:break
        else:return rows
    raise AssertionError()

def route(x,t,F,B,goal,keep,g,save):
    name,j,s=x['id']
    A=prefix(name,j,g,s,'begin')
    assert A['pieces'][s+1:s+6]==x['tape'][:5] and A['garbage'][100-x['left']:99]==x['holes'][:-1]
    plans=pilot(F,B,goal,keep)
    deliveries=[]
    proof=[]
    choices={}
    for k,link in plans:
        w=x['words'][k]
        p=min((p for (l,q),p in t[2] if l==link and w.startswith(q)),key=lambda p:len(p))
        # A policy can only use symbols previously revealed, even within a
        # group of paths which share just one terminal exit.
        for n,cmd in enumerate(p):
            state=tuple(p[:n]),w[:n]
            assert choices.setdefault(state,cmd)==cmd
        pieces,holes=pad(A['pieces'][:s+1]+x['tape']+w,A['garbage'][:-1]+x['holes'][-1])
        item=dict(tag=w,pieces=pieces,garbage=holes,keys=A['keys']+p)
        deliveries.append(item)
        proof.append([w,link,p])
    runs=run(deliveries)
    for w,link,p in proof:
        rows=runs[w]
        assert rows[s][:6]==[100-x['left'],x['left'],x['b']+[0]*6,x['hold'],x['tape'][0],list(x['tape'][1:])]
        assert rows[-1][:2]==[100,0]
        for a in link:
            n,d,b,h=t[1][str(a)]
            assert rows[s+n][:4]==[100-x['left']+d,x['left']-d,b,h]
        n,d,_,_=t[1][str(link[-1])]
        assert d==x['cross'] and rows[s+n-1][8]==1
    if save:return [proof,deliveries]
    return [proof,[]]

def study(z,t,g,mode,save):
    B,d,by=extract(z,t,mode)
    F,O=precompute(d)
    goals=front(F,B)
    if not goals:return None
    reps=conditional(F,B)
    assert front(F,B,reps)==goals
    alone={}
    for goal in goals:
        alone[goal]=certify(F,B,[goal])
    family=certify(F,B,goals) if len(goals)>1 else alone[goals[0]]
    chosen=min((goal for goal in goals if goal.bit_count()==goals[0].bit_count()),key=lambda v:len(alone[v][0]))
    data=[]
    for goal in goals:
        keep,clauses=alone[goal]
        steps=route(z,t,F,B,goal,family[0],g,save)
        assert len(steps[0])==goal.bit_count()
        if mode:
            for w,_,p in steps[0]:
                assert by[len(p)-z['left']]>>z['words'].index(w)&1
        if goal==chosen and keep!=family[0]:
            solo=route(z,t,F,B,goal,keep,g,save)
        else:solo=None
        data.append([goal,keep,clauses,steps,solo])
    return [chosen,data,family]

def verify():
    cases=list(inputs())
    count=collections.Counter()
    with open('target/proofs','w') as out,open('target/selected','w') as more:
        for i,((x,g),t,L) in enumerate(zip(cases,read('input.result'),read('menus'),strict=True)):
            for mode in (0,1):
                s=study(x,t,g,mode,False)
                if not s:assert not L[mode];continue
                v,rows,(menu,cuts)=s
                assert len(menu)==len(L[mode][4])
                assert len(L[mode][3])==len(next(k for m,k,*_ in rows if m==v))
                count.update(histories=1,fronts=len(rows),cuts=len(cuts))
                for goal,_,_,seq,solo in rows:
                    for R in [seq,solo]:
                        if R is not None:count.update(routes=len(R[0]),locks=sum(len(p)for _,_,p in R[0]))
                dump(out,[i,mode,s])
        print('history',dict(count))
        special=[235,262,280,284]
        for j,(x,t) in enumerate(zip(read('v'),read('v.result'),strict=True)):
            if j not in special:continue
            i=x['root']
            s=study(x,t,cases[i][1],0,True)
            v,rows,(menu,cuts)=s
            B,d,by=extract(x,t)
            assert by[0]==by[1]==0
            F,O=precompute(d)
            keep={e for e,m in O.items()if m in maximal(O.values())}
            table=[[a,evaluate({a:c},B),evaluate({a:c},B,keep)]for a,c in sorted(F.items())]
            print('variant',j,scan(x,t),[len(r[1])for r in rows],len(menu),len(cuts),table,flush=True)
            dump(more,[j,x,s,table])
if __name__=='__main__':verify()
