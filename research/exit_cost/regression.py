"""Differential checks of conditional values and the archived paths."""
from case import FORMS
import csv, json, subprocess, sys
from pathlib import Path
from public import games, PIECES, encode, forms

def window(o):
    g=o['garbage_rows']
    b=o['rows'][g:]
    while b and not b[-1]: b.pop()
    return tuple(b)

def place(c,x,p,dig_only=False):
    top=1023^(1<<x)
    rows=(top,)+c+(0,)*4
    for _,m,_ in FORMS[p]:
        if dig_only and m[0]!=1<<x:continue
        for i in range(1 if dig_only else len(c)+2):
            if any(rows[i+j]&v for j,v in enumerate(m)): continue
            if i and not any(rows[i+j-1]&v for j,v in enumerate(m)): continue
            after=list(rows)
            for j,v in enumerate(m):after[i+j]|=v
            b=[r for r in after[1:] if r!=1023]
            while b and not b[-1]:b.pop()
            yield tuple(b),int(i==0)

def recheck(folder,binary):
    # Recompute the last decision before the last reveal for all three
    # deadlines. Enumerate actions with the independent matrix table, fan
    # out all remaining pieces, query deterministic feasibility only.
    queries={}
    decisions=[]
    seen=0
    for limit in (9,10,11):
        with (folder/f'causal{limit}.csv').open() as f:
            results={(int(r['i']),int(r['step'])):r for r in csv.DictReader(f)}
        for i,a,t,j,k,g in games():
            if a!='branch' or (i,1) not in results:continue
            holes=''.join(str((1023^m).bit_length()-1) for m in g[t]['rows'][:g[t]['garbage_rows']][::-1])[:7]
            if limit==9:
                for offset in range(j):
                    src,dst=g[t+offset:t+offset+2]
                    dig=src['remaining']-dst['remaining']
                    v=window(dst),dig
                    obs=src['current'],src['hold']
                    x=int(holes[g[t]['remaining']-src['remaining']])
                    assert any(left==dst['hold'] and v in set(place(window(src),x,p))
                               for p,left in (obs,obs[::-1]))
                    seen+=1
            step=limit-7
            o=g[t+step]
            d=g[t]['remaining']-o['remaining']
            # Draw law reconstructed independently from the partial bag.
            q=''.join(u['current'] for u in g[t:t+step])+o['current']+''.join(o['next'])
            used=o['locked']%7
            choices=sorted(set(PIECES)-set(q[-used:] if used else ''))
            r=results[i,step+1]
            assert len(choices)==int(r['n'])
            alternatives=[]
            current=(o['current'],o['hold'])
            for p,h in sorted({current,current[::-1]}):
                for b,gain in place(window(o),int(holes[d]),p,step-d>=2):
                    tasks=[(step+1,d+gain,h,127,len(b),*b,q+new,holes,limit,0) for new in choices]
                    for task in tasks:queries[task]=None
                    alternatives.append((tasks,b==window(g[t+step+1]) and h==g[t+step+1]['hold']
                                         and gain==o['remaining']-g[t+step+1]['remaining']))
            decisions.append((alternatives,r))
    lines=subprocess.check_output([binary],text=True,input=encode([*forms(),*queries])).splitlines()
    answer=dict(zip(queries,[int(v[0]) for v in lines],strict=True))
    for options,r in decisions:
        counts=[(sum(answer[v] for v in tasks),actual) for tasks,actual in options]
        assert max(n for n,_ in counts)==int(r['before'])
        assert {n for n,x in counts if x}=={int(r['placed'])}
    stats=dict(transitions=seen,bellman_pairs=len(decisions),deterministic_queries=len(queries))
    print(stats)
    (folder/'regression.json').write_text(json.dumps(stats,indent=2)+'\n')

if __name__=='__main__':recheck(Path(sys.argv[1]),sys.argv[2])
