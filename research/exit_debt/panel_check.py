"""Replay all positive witnesses and classify the timing constraints."""
from collections import Counter
import sys,gzip,json
from pathlib import Path
sys.path.insert(0,'../o_choice')
from witness import holes,TYPES,advance,placements


def classify(v):
    if len(v)==1:
        assert v==[3]
        return 'over'
    if v[0]==2:v=v[:-1]
    s=v[0]
    e=v[1:7:2]+[s]
    b=v[2:7:2]+[s]
    assert e==sorted(e) and all(a<=x<=s for a,x in zip(e,b))
    if v[7]:
        assert e==b
        return 'joint'
    if e!=b:
        assert len(v)==8
        return 'direct'
    assert len(v)==9 and set(e)=={0,1,2}
    return 'triple' if v[8] else 'earlier'

def shape_test(o):
    # Independently relax all input movement, entry and ceiling constraints.
    # Count every supported path ending at the first attainment of its target.
    h=holes(o)
    assert o['hold']=='S' and o['current']+''.join(o['next'])=='OTZISO'
    assert h[:4]==[8,3,6,3] and not any(o['rows'][o['garbage_rows']:])
    totals=Counter()
    def visit(cap,r,s):
        d=s.count('D')
        if s.endswith('D'):totals[s]+=1
        if d==4:return
        cur='OTZISO'[len(s)]
        for p,u in sorted({(r,cur),(cur,r)}):
            for dig in range(int(s.count('P')==2),2):
                for a,_ in placements(cap,h[d],p,dig):
                    visit(a,u,s+'PD'[dig])
    visit((),'S','')
    assert all(totals[k]for k in ['DDPD','DDPPDD','PDDDPD'])
    assert not totals['DDD'] and not totals['DDPDPD']
    assert min(len(k)for k in totals if k.count('D')==4)==6
    return dict(sorted(totals.items()))

def run(path):
    counts=Counter()
    starts={}
    different=[]
    examples=[]
    checked=0
    detail={}
    obs={}
    for game in range(64):
        with gzip.open(f'../return_path/blind/{game:02d}.jsonl.gz')as f:
            for line in f:
                o=json.loads(line).get('observation')
                if not o:continue
                counts['observations']+=1
                if o['hold'] and o['garbage_rows']>=4:obs[game,o['locked']]=o
    for v in map(json.loads,open(path)):
        game,t=v['game'],v['t']
        o=obs.pop((game,t))
        h=holes(o)
        q=o['current']+''.join(o['next'])+TYPES
        lo,hi=v['lo'],v['hi']
        tag=classify(lo)
        if lo!=hi:different.append([game,t,lo,hi])
        starts.setdefault(tag,set()).add(game)
        counts[tag]+=1
        if tag=='triple':examples.append([game,t])
        if lo[0]==2:
            assert lo[-1] in (1,2)
            counts['width'+str(lo[-1])]+=1
            if lo[-1]==2:starts.setdefault('split',set()).add(game)
        if lo[0]!=3:
            counts[f'by{4+lo[0]}exact']+=1
            for i in (1,2,3):
                counts['conflict'+str(i)]+=lo[2*i]>lo[2*i-1]
        got=set()
        for goal,spare,i,early,trace in v['proofs']:
            state=o
            times=[]
            letters=''
            caps=[]
            for j,keys in enumerate(trace):
                assert j<6
                letters+=state['hold'] if keys[0]=='Hold' else state['current']
                nxt=advance(state,keys,q[j:],h[len(times):])
                if nxt['remaining']<state['remaining']:times.append(j+1)
                cap=nxt['rows'][nxt['garbage_rows']:]
                while cap and cap[-1]==0:cap.pop()
                caps.append(cap)
                state=nxt
                checked+=1
            assert times[-1]==len(trace) and len(times)==goal and len(trace)<=goal+spare
            assert all(time-j-1>=lo[2*j+1] for j,time in enumerate(times[:3]))
            if i==-1:assert times==[j+1+x for j,x in enumerate(early)]
            if i>0:assert times[i-1]<=i+early
            got.add(tuple(times))
            if (game,t)==(45,115) and tuple(times) in [(1,2,4),(1,2,5,6),(2,3,4,6)]:
                detail[str(times)]=dict(letters=letters,keys=trace,caps=caps)
        if lo[0]!=3:
            assert min(v[-1]for v in got if len(v)==4)==4+lo[0]
            e=lo[1:7:2]+[lo[0]]
            target=tuple(j+1+x for j,x in enumerate(e))
            for i in range(3):
                assert min(x[i]for x in got if len(x)>i)==target[i]
                assert min(x[i]for x in got if len(x)==4)==lo[2*i+2]+i+1
            if lo[0]==2:
                ideal=tuple(j+1+x for j,x in enumerate(lo[2:7:2]+[2]))
                assert (ideal in got)==(lo[-1]==1)
            if tag=='joint':assert target in got
            if tag=='triple':
                for i in range(4):
                    for j in range(i+1,4):
                        assert any(len(x)>j and x[i]==target[i] and x[j]==target[j] for x in got)
        if (game,t)==(45,115):
            case=dict(observation=o,supported=shape_test(o),routes=detail)
            assert len(detail)==3
    assert not obs
    return dict(counts=counts,starts={k:len(v)for k,v in starts.items()},replayed=checked,
                mismatches=different,triples=examples,case=case)
if __name__=='__main__':print(json.dumps(run(sys.argv[1]),indent=2))
