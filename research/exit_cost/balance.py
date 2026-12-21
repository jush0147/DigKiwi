"""Decompose the causal ceiling on each replayed prefix, without merging deadlines."""
import csv, json, sys
from pathlib import Path
from fractions import Fraction
from collections import defaultdict

def balance(folder,limit):
    events={}
    for line in (folder/f'frontier{limit}.jsonl').read_text().splitlines():
        i,deadline,t,mode,hd,possible,n,route=json.loads(line)
        if not hd: events[i,t,mode]=possible
    logs=defaultdict(list)
    with (folder/f'causal{limit}.csv').open() as f:
        for r in csv.DictReader(f):
            i,t=int(r['i']),int(r['step'])
            a=Fraction(int(r['before']),int(r['n']))
            b=Fraction(int(r['placed']),int(r['n']))
            c=Fraction(int(r['revealed']),int(r['n_after']))
            assert a>=b and a-b==Fraction(r['action_loss'])
            assert c-b==Fraction(r['reveal_change'])
            assert bool(a)==events[i,t-1,'public']
            assert bool(b)==events[i,t,'placed']
            assert bool(c)==events[i,t,'public']
            if t>1: assert logs[i][-1][-1]==a
            logs[i].append((a,b,c))
    assert len(logs)==54
    if limit==11:
        assert logs[71][4]==(1,0,0)
    if limit==12:
        assert logs[71][4]==(1,Fraction(1,2),0)
    start=sum(v[0][0] for v in logs.values())
    end=sum(v[-1][2] for v in logs.values())
    assert end==int(end)
    rows=[(i,t,a,b,c) for i,log in logs.items() for t,(a,b,c) in enumerate(log,1)]
    def total(key):
        return float(sum(key(a,b,c) for i,t,a,b,c in rows))
    assert sum((a-b)-(c-b) for i,t,a,b,c in rows)==start-end
    return dict(initial=float(start),end=int(end),
        decision=total(lambda a,b,c:a-b),bad_reveal=total(lambda a,b,c:max(0,b-c)),
        good_reveal=total(lambda a,b,c:max(0,c-b)),
        decisions=sum(a>b for i,t,a,b,c in rows),partial=sum(a>b>0 for i,t,a,b,c in rows),
        partial_loss=total(lambda a,b,c:(a-b) if b else 0),
        openings_with_loss=len({i for i,t,a,b,c in rows if a>b}),
        after_two=dict(
            decisions=sum(a>b for _,t,a,b,c in rows if t>=3),
            partial=sum(a>b>0 for _,t,a,b,c in rows if t>=3),
            loss=float(sum(a-b for _,t,a,b,c in rows if t>=3)),
            partial_loss=float(sum(a-b for _,t,a,b,c in rows if t>=3 and b))),
        step_loss=[float(sum(a-b for i,t,a,b,c in rows if t==s)) for s in range(1,9)])

if __name__=='__main__':
    folder=Path(sys.argv[1])
    data={l:balance(folder,l) for l in map(int,sys.argv[2:])}
    text=json.dumps(data,indent=2)+'\n'
    (folder/'balance.json').write_text(text)
    print(text)
