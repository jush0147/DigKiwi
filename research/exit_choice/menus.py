"""Exact policy families, safe substitutions and minimum physical exit menus."""
from score import *
import math

def front(F,B,allowed=None):
    values=[]
    for bs in F.values():
        U=[union(m for e,m in c.items() if allowed is None or e in allowed) for c in bs.values()]
        boxes=[maximal(q&v for v in U) or [0] for q in B.values()]
        values.extend(union(t) for t in itertools.product(*boxes))
    return maximal(values)

def conditional(F,B):
    # Binary rows with a fixed first and second action. An exit can inherit
    # all promises of a removed exit even when the revealed words are reweighted.
    masks=collections.defaultdict(int)
    for i,c in enumerate(c for bs in F.values() for c in bs.values()):
        for e,m in c.items():masks[e]|=m<<(42*i)
    first={}
    for e,v in masks.items():first.setdefault(v,e)
    return sorted(first[m] for m in maximal(first))

def bestplan(F,B,allowed):
    # Canonical optimal deterministic choices and one terminal exit per covered word.
    best=(-1,None)
    for a,cs in sorted(F.items()):
        use={}; byword={}
        for q,m in B.items():
            candidates=[]
            for b,es in cs.items():
                u=m&union(r for e,r in es.items() if e in allowed)
                candidates.append((u.bit_count(),-b,u))
            _,neg,u=max(candidates)
            use[q]=-neg
            for bit in bits(u):
                byword[bit.bit_length()-1]=min(e for e,v in cs[-neg].items() if e in allowed and bit&v)
        if len(byword)>best[0]:best=len(byword),[a,use,byword]
    return best

def cover(O,target):
    reps={}
    for e,m in O.items():reps.setdefault(m,e)
    ms=maximal(reps)
    @lru_cache(None)
    def rec(need):
        if not need:return ()
        bit=need&-need
        return min(((reps[m],)+rec(need&~m) for m in ms if m&bit),key=lambda t:(len(t),t))
    return sorted(rec(target))

def enough(F,B,goals,allowed):
    for goal in goals:
        if not any(all(any((need & union(m for e,m in cs.items() if e in allowed))==need
                          for cs in bs.values()) for q in B.values() if (need:=goal&q))
                   for bs in F.values()):return False
    return True

def minimum(F,B,goals,reps,all_prior):
    # To preserve one optimal mask it suffices to consider a single first move.
    # For every prior one menu must preserve all inclusion-maximal masks.
    if not goals:return []
    if all_prior and len(goals)>1:
        pools=[reps]
    else:
        pools=[conditional({a:bs},B) for a,bs in F.items()
               if enough({a:bs},B,[goals[0]],reps)]
    for n in range(1,len(reps)+1):
        for pool in pools:
            for keep in itertools.combinations(pool,n):
                if enough(F,B,goals,keep):return list(keep)
    raise AssertionError()

def analyze(x,T,fast):
    B,d,by=extract(x,T,fast)
    if not d:return None
    F,O=precompute(d)
    safe=conditional(F,B)
    full=front(F,B)
    assert full==front(F,B,safe)
    value=evaluate(F,B)
    assert value==full[0].bit_count()
    oracle=cover(O,union(O.values()))
    uniform=min((minimum(F,B,[target],safe,False) for target in full if target.bit_count()==value),
                key=lambda k:(len(k),k))
    family=minimum(F,B,full,safe,True)
    assert evaluate(F,B,uniform)==value and front(F,B,family)==full
    # Independent simple check of the size-one case without substitutions.
    stats=scan(x,T,fast)
    assert (len(uniform)==1)==(stats[2]==value)
    n,policy=bestplan(F,B,uniform)
    assert n==value
    return [by,full,oracle,uniform,family,safe,policy]

def report(zs,ts,filename):
    c=[collections.Counter(),collections.Counter()]
    for_lines=[]
    with open('target/'+filename,'w') as out:
        for i,(x,t) in enumerate(zip(zs,ts,strict=True)):
            row=[]
            for j in [0,1]:
                v=analyze(x,t,j);row.append(v)
                if v is None:continue
                by,full,oracle,uniform,family,safe,p=v
                c[j].update(positive=1,reachable=union(by).bit_count(),strict=full[0].bit_count(),safe=len(safe),
                            prior=len(full)>1,same_width=len(uniform)==len(family))
                for name,l in [('oracle',oracle),('uniform',uniform),('family',family)]:
                    c[j][name,len(l)]+=1
                if len(uniform)>1 or len(full)>1 or len(oracle)>1:
                    for_lines.append([i,j,x['id'],by,full,oracle,uniform,family,len(safe)])
            dump(out,row)
    for i in (0,1):print(i,dict(c[i]))
    for t in for_lines:print(*t)

if __name__=='__main__':report(read('input'),read('input.result'),'menus')
