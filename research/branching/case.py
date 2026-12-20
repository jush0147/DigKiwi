"""Independent, unrestricted-height counterexample. Holes and bag read from the public spawn."""
from collections import Counter
from functools import cache
from itertools import permutations
from pathlib import Path
import json
import sys
from reference import FORMS,PIECES
from study import historical,unseen

OBS=list(historical(6))[5][63]['observation']
assert unseen(OBS)==127 and OBS['hold']=='S' and OBS['current']=='L'
Q=OBS['current']+''.join(OBS['next'])
G=OBS['garbage_rows']
HOLES=OBS['rows'][:G][::-1]
CAP=tuple(OBS['rows'][G:G+2])
assert G==8 and not any(OBS['rows'][G+2:])

def place(cap,d,p,strict,hd):
    b=(HOLES[d],)+cap+(0,0,0,0)
    for x,rows,bottom in FORMS[p]:
        if strict and (bottom.count(0)!=1 or HOLES[d]>>(x+bottom.index(0))&1): continue
        def ok(i):
            return all(not (b[i+j]&v) for j,v in enumerate(rows))
        for i in range(len(cap)+1,-1,-1):
            if not ok(i) or (i and ok(i-1)):continue
            if not strict or i==0:
                post=list(b)
                for j,row in enumerate(rows):post[i+j]|=row
                after=tuple(a for a in post[1:] if a!=1023)
                while after and not after[-1]:after=after[:-1]
                yield after,d+int(i==0),(p,x,i-1,rows)
            if hd:break

def run(first,goal,hd):
    words=[''.join(w) for w in permutations(PIECES,goal-4)]
    all_words=(1<<len(words))-1
    groups={w[:t]:sum(1<<j for j,v in enumerate(words) if v.startswith(w[:t]))
            for w in words for t in range(len(w)+1)}
    supply={(t,p):sum(1<<j for j,w in enumerate(words) if w[t]==p)
            for t in range(len(words[0])) for p in PIECES}
    # Fixed physical first landing. Both directly dig at x=4 (hole column 5).
    root,=[(c,d,'S' if first=='L' else 'L',token)
               for c,d,token in place(CAP,0,first,True,True) if token[1]==4]
    stats=Counter()
    def edges(t,c,d,h):
        for p in ([Q[t]] if t<6 else PIECES):
            allowed=all_words if t<6 else supply[t-6,p]
            for now,left in sorted({(h,p),(p,h)}):
                for board,nd,token in place(c,d,now,t-d==2,hd):
                    yield (board,nd,left),token,allowed
    ends=set()
    @cache
    def solve(t,c,d,h):
        stats[t,d]+=1
        if d==6:ends.add((t,c,h))
        if d==goal:return all_words
        if t==goal+2:return 0
        # At t=1 only a is known. At t=2 b has arrived as well.
        possible=0
        for child,token,mask in edges(t,c,d,h):
            possible|=mask&solve(t+1,*child)
        return possible
    def common(t,state,mask):
        # The oracle union suffices for an upper bound. To prove matching
        # public achievability, find an action preserving its entire set.
        if state[1]==goal:return []
        plans=[]
        for child,token,allowed in edges(t,*state):
            if mask & allowed != mask:continue
            if mask & solve(t+1,*child)!=mask:continue
            if t>=len(words[0]):
                rest=common(t+1,child,mask)
                if rest is not None:return [(token,mask)]+rest
            else:
                plans=[(token,mask)]
                for prefix,group in groups.items():
                    if len(prefix)!=t+1 or not mask&group:continue
                    rest=common(t+1,child,mask&group)
                    if rest is None:break
                    plans.extend(rest)
                else:return plans
        return None
    c,d,h,first_move=root
    ok=solve(1,c,d,h)
    results=dict(total=len(words),upper=ok.bit_count(),states=sum(stats.values()),post=c)
    if first=='S' and goal==6:
        masks=sorted({b[0] for t,b,h in ends})
        assert all(t==8 and b[0] & (HOLES[6]^1023) for t,b,h in ends)
        results.update(ends=len(ends),first_rows=masks)
    if not hd and first=='L':
        # Also allow any grounded first move, including non-dig setups.
        feasible=[]
        actions=0
        for board,nd,left,token in [(bb,ii,held,m) for p,held in [('S','L'),('L','S')]
                 for bb,ii,m in place(CAP,0,p,False,False)]:
            actions+=1
            n=solve(1,board,nd,left).bit_count()
            if n:feasible.append(dict(move=token,upper=n))
        results.update(initial=actions,positive=feasible)
    traces={}
    if hd:
        plan=[(first_move,ok)]
        for p in PIECES:
            subset=ok&groups[p]
            if subset:
                tail=common(1,(c,d,h),subset)
                if tail is None:break
                plan.extend(tail)
        else:
            traces={w:[m for m,mask in plan if mask>>i&1] for i,w in enumerate(words) if ok>>i&1}
        results['public']=len(traces)
    solve.cache_clear()
    return results,traces

def main(folder):
    summary={}
    proofs={}
    for p in 'SL':
        for goal in (6,7):
            k=p+str(goal)
            for hd in (True,False):
                data,witness=run(p,goal,hd)
                print(k,hd,data,flush=True)
                summary[k+('_direct' if hd else '_relaxed')]=data
                if hd:proofs[k]=witness
    (folder/'example.json').write_text(json.dumps(dict(observation=OBS,counts=summary,routes=proofs),separators=(',',':'))+'\n')

if __name__=='__main__': main(Path(sys.argv[1]))
