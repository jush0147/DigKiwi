"""Replay the table one bag at a time and verify the public decision rule."""
import csv,gzip,json,sys
from pathlib import Path
from itertools import permutations
from collections import Counter
from inputs import TYPES,o,h,q
from witness import advance
from physical import shapes
from reversal import support

def check(d):
    routes=json.load(open(d/'routes.json'))
    plans=list(csv.DictReader(open(d/'policies.csv')))
    results=json.load(open(d/'solution.json'))['objectives']
    assert [v['bag']for v in plans]==list(map(''.join,permutations(TYPES)))
    old={v['bag'][:3]:v for v in json.load(gzip.open('../o_choice/results/reversal-routes.json.gz'))['tests']}
    stem=next(iter(old.values()))['route'][:7]
    # The original lower bound on T7. The controls below attain it.
    for word in [q+p for p in TYPES]+[q+'OS']:
        assert not support(word,7)['endpoints']
    out={}
    memory={}
    checks=0
    for policy in list(plans[0])[1:]:
        decisions={}
        hist=Counter()
        all7=set()
        counts=[0]*5
        wins=[]
        for row in plans:
            bag=row['bag']
            i=int(row[policy])
            route=routes[i]
            path=route['path']
            if policy.startswith('fixed'):
                n=int(policy[5])
                assert path[:n]==stem[:n]
            if policy=='previous':
                v=old[bag[:3]]
                assert path[:len(v['route'])]==v['route']
            all7.add(tuple(map(tuple,path[:7])))
            # Recompute Hold for each actual source and each initial prefix.
            stream=q+bag+TYPES
            if (bag,i) not in memory:
                state=o
                answers=[]
                times=[]
                for t,((p,r,x,y),inputs) in enumerate(zip(path,route['keys'],strict=True)):
                    assert not 'Hold' in inputs
                    key=tuple((['Hold'] if TYPES[p]!=state['current'] else [])+inputs)
                    bits=shapes[p,r,x]
                    g=state['garbage_rows']
                    expected=state['rows'].copy()
                    for j,m in enumerate(bits):
                        z=g+y+j
                        assert 0<=z<20 and not expected[z]&m
                        expected[z]|=m
                    cap=[a for a in expected[g:] if a!=1023]
                    assert g+len([a for a in cap if a])<=20
                    nxt=advance(state,key,stream[t:],h[len(times):])
                    assert nxt['hold']==(state['current'] if key[0]=='Hold' else state['hold'])
                    assert state['remaining']-nxt['remaining']==(y==-1)
                    assert [m for m in cap if m]==[m for m in nxt['rows'][nxt['garbage_rows']:] if m]
                    if y==-1:times.append(t+1)
                    answers.append(key)
                    state=nxt
                    checks+=1
                memory[bag,i]=answers,times
            answers,times=memory[bag,i]
            for t,k in enumerate(answers):
                obs=t,bag[:max(0,min(6,t-1))]
                assert decisions.setdefault(obs,k)==k
                if policy=='previous' and t<len(v['route']):assert list(k)==v['steps'][t]['keys']
            a=len(times)>=7 and times[6]==9+(bag[:2]=='OS')
            b=len(times)==9 and times[8]<=12
            c=len(times)==9 and times[8]<=13
            if not(a or c):assert len(path)==7
            hist[(times[6] if len(times)>=7 else 0,times[8] if c else 0)]+=1
            for j,hit in enumerate([a,b,c,a and b,a and c]):counts[j]+=hit
            wins.append((b,c))
        if policy=='fixed7':base=wins
        def losses(before,after):
            return [sum(x[j]and not y[j] for x,y in zip(before,after))for j in range(2)]
        assert results[policy]==dict(counts=counts,lost=losses(base,wins),gained=losses(wins,base))
        out[policy]=dict(counts=counts,stems=len(all7),histogram={f'{a}/{b}':n for (a,b),n in sorted(hist.items())})
    return dict(replayed_locks=checks,world_routes=len(memory),routes=len(routes),policies=out)
if __name__=='__main__':print(json.dumps(check(Path(sys.argv[1])),indent=2))
