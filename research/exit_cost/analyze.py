"""Check monotonicity, separate action from revelation, report finite counts."""
from collections import Counter,defaultdict
from measure import table
import csv, json, subprocess, sys
from pathlib import Path
from public import games, HERE, PIECES
from study import unseen

def analysis(folder):
    samples={i:(t,j,k,g) for i,a,t,j,k,g in games()
             if a=='branch' and j<=8 and g[t]['garbage_rows']>=7}
    assert len(samples)==54
    outcomes=[]
    verification=[]
    for lim in range(9,13):
        series=defaultdict(dict)
        for line in (folder/f'frontier{lim}.jsonl').read_text().splitlines():
            i,limit,s,mode,hd,ok,n,route=json.loads(line)
            assert limit==lim and i in samples
            t,j,k,g=samples[i]
            v=series[i]
            assert (s,mode,hd) not in v
            v[s,mode,hd]=ok,route
            if hd: assert ok<=v[s,mode,0][0]
            if not ok:
                assert not route
                continue
            o=g[t+s]
            gain=g[t]['remaining']-o['remaining']
            start=g[t+s-(mode=='placed')]
            seen=6-int(mode=='placed')
            mask=unseen(start)
            assert s+len(route)<=limit
            for u,(src,p,r,x,y) in enumerate(route):
                if mode=='realized' or u<seen:
                    assert PIECES[src]==g[t+s+u]['current']
                else:
                    assert (mask>>src)&1
                    mask=(mask^(1<<src)) or 127
                if y==-1: gain+=1
                if gain<6:assert s+u+1<8
            assert gain==7 and route[-1][-1]==-1
            if hd: verification.append(json.dumps([o,route],separators=(',',':')))
        for i,(t,j,k,g) in samples.items():
            v=series[i]
            reason='survives'
            step=before_hd=on_tape=uses_unknown=''
            tape_loss=''
            prev=1
            for s in range(j+1):
                now=v[s,'public',0][0]
                real=v[s,'realized',0][0]
                assert real<=now and real<=prev
                if prev and not real:tape_loss=s
                prev=real
                if s:assert now<=v[s,'placed',0][0]<=v[s-1,'public',0][0]
                if not now and reason=='survives':
                    step=s
                    if not s: reason='initial'
                    else:
                        reveal=v[s,'placed',0][0]
                        reason='reveal' if reveal else 'action'
                        before=(s,'placed') if reveal else (s-1,'public')
                        before_hd,witness=v[*before,1]
                        if before_hd:
                            uses_unknown=int(len(witness)>6-reveal)
                            if reveal:assert uses_unknown
                            on_tape=int(all(PIECES[m[0]]==g[t+before[0]+l]['current']
                                            for l,m in enumerate(witness)))
            assert now==real  # six new sources are enough from the sixth dig
            assert int(k<=lim)<=real
            outcomes.append(dict(i=i,deadline=lim,loss=reason,step=step,previous_direct=before_hd,
                previous_used_unseen=uses_unknown,previous_matches_tape=on_tape,
                realized_loss_step=tape_loss,observed=int(k<=lim)))
        assert set(series)==set(samples)
    table(folder/'loss.csv',outcomes)
    check=subprocess.check_output(['node',HERE/'verify.mjs',folder],input='\n'.join(verification),text=True)
    (folder/'verified.json').write_text(check)
    print(check)
    summary={}
    for lim in range(9,13):
        rows=[r for r in outcomes if r['deadline']==lim]
        item=dict(Counter(r['loss'] for r in rows))
        for reason in ('action','reveal'):
            group=[r for r in rows if r['loss']==reason]
            for label,pred in [('direct',lambda r:r['previous_direct']),
                               ('within_preview',lambda r:r['previous_used_unseen']==0),
                               ('matches_tape',lambda r:r['previous_matches_tape']==1)]:
                item[reason+'_'+label]=sum(pred(r) for r in group)
        item['achieved']=sum(r['observed'] for r in rows)
        item['oracle_initial_no']=sum(r['realized_loss_step']==0 for r in rows)
        summary[lim]=item
    costs=list(csv.DictReader((folder/'costs.csv').open()))
    pairs=list(zip(costs[::2],costs[1::2],strict=True))
    assert len(pairs)==73 and all(u['i']==v['i'] and (u['arm'],v['arm'])==('wide','branch') for u,v in pairs)
    data={}
    for variant in ['sealed',*('k'+str(k) for k in range(1,7)),'upper','actual']:
        cost=lambda r:int(r[variant])+int(variant=='sealed')
        gap=[int(v['at6'])+cost(v)-int(u['at7']) for u,v in pairs]
        data[variant]=dict(sum_wide=sum(cost(u) for u,v in pairs),sum_branch=sum(cost(v) for u,v in pairs),
                           total_gap_vs_actual_wide=sum(gap),later=sum(x>0 for x in gap))
    precise={arm:sum(r['k6']==r['upper'] for r in costs if r['arm']==arm) for arm in ['wide','branch']}
    stats=dict(frontier=summary,exit_delays=data,exact_capped=precise,
               capped_no_six=sum(r['k6']=='7' for r in costs),
               k4_not_k6=sum(r['k4']!=r['k6'] for r in costs))
    print(json.dumps(stats,indent=2))
    (folder/'summary.json').write_text(json.dumps(stats,indent=2)+'\n')
if __name__=='__main__': analysis(Path(sys.argv[1]))
