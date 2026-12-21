"""Retrospective diagnostics. Never import from a policy."""
import json, subprocess, sys
from pathlib import Path
from public import games, forms, encode
from study import unseen

def requests(i, t, j, k, g, limit):
    o=g[t]
    if j>8 or o['garbage_rows']<7: return
    hs=''.join(str((1023^m).bit_length()-1) for m in o['rows'][:o['garbage_rows']][::-1])[:7]
    # The realized tape is for hindsight queries and equality checks only.
    word=''.join(x['current'] for x in g[t:t+limit])
    for step in range(j+1):
        u=g[t+step]
        d=o['remaining']-u['remaining']
        b=u['rows'][u['garbage_rows']:]
        while b and not b[-1]: b.pop()
        assert len(b)<=6
        assert hs[d]==str((1023^u['rows'][u['garbage_rows']-1]).bit_length()-1)
        for mode in (['public'] if not step else ['placed','public'])+['realized']:
            f=limit if mode=='realized' else min(limit,step+6-(mode=='placed'))
            # The post-placement query retains precisely the previous spawn's queue.
            src=g[t+f-6]
            q=''.join(x['current'] for x in g[t:t+f-6])+src['current']+''.join(src['next'])
            assert q==word[:f]
            for direct in (0,1):
                yield (i,limit,step,mode,direct), (step,d,u['hold'],unseen(src),len(b),*b,q,hs,limit,direct)

def run(binary,limit,folder):
    data=[x for i,a,t,j,k,g in games() if a=='branch' for x in requests(i,t,j,k,g,limit)]
    # Reuse identical questions after all relevant sources have become visible.
    unique=dict.fromkeys(args for _,args in data)
    raw=encode([*forms(),*unique])
    lines=subprocess.check_output([binary],input=raw,text=True).splitlines()
    assert len(unique)==len(lines)
    answers=dict(zip(unique,lines))
    with (folder/f'frontier{limit}.jsonl').open('w') as out:
        for key,args in data:
            y,n,*route=answers[args].split()
            assert bool(int(y))==bool(route)
            moves=[list(map(int,a.split(','))) for a in route]
            print(json.dumps([*key,int(y),int(n),moves],separators=(',',':')),file=out)
    print(limit,len(data),len(unique),sum(int(x.split()[1]) for x in lines),flush=True)

if __name__=='__main__': run(sys.argv[1],int(sys.argv[2]),Path(sys.argv[3]))
