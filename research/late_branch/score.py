"""Registered paired and structural summaries. One bootstrap unit per game."""
from pathlib import Path
from collections import Counter,defaultdict
from statistics import mean,median
import csv,json,gzip,sys
import numpy as np
names='F fixed3 fixed2 V oracle wide1 K early3 early2 J earlyOracle earlyWide wait safe'.split()
src=Path('blind')

def inputs(i):
    *rows,end=map(json.loads,gzip.open(src/f'{i:02d}.jsonl.gz'))
    return rows,end,json.load(gzip.open(src/f'{i:02d}.json.gz'))

def write(d,name,items):
    with open(d/(name+'.csv'),'w')as f:
        w=csv.DictWriter(f,items[0].keys(),lineterminator='\n')
        w.writeheader()
        w.writerows(items)

def arrival(trace,left):
    # Elapsed locks to each additional dig starting at the selected decision.
    r=[v['remaining']for v in trace]+[left]
    return [i+1 for i,(a,b)in enumerate(zip(r,r[1:])) if b<a]

def summarize(x):
    return dict(n=len(x),mean=mean(x),best=min(x),median=median(x),failures=x.count(241),
                hits={k:sum(v<=k for v in x)for k in (175,170,165,159,156)},
                zero_hit_upper=1-.05**(1/len(x)),histogram=dict(sorted(Counter(x).items())))

def clock(x):
    return dict(n=len(x),mean=mean(x),p50_p95_p99_max=np.quantile(x,[.5,.95,.99,1]).tolist(),
                over250=sum(v>250 for v in x))

def structural(a):
    sums={k:sum(v[k]/v['worlds']for v in a)for k in names}
    F,V,J,K=(sums[k]for k in ['F','V','J','K'])
    gap=V-F
    return dict(windows=len(a),positive=sum(v['V']>0 for v in a),actual=sum(v['hit']for v in a),
                realized=dict(zip(['F','V','J','wait','safe'],map(sum,zip(*(v['wins']for v in a))))),
                mass=sums,loss={k:V-y for k,y in sums.items()},last=dict(sorted(Counter(v['last']for v in a).items())),
                status=dict(Counter(v['status']for v in a)),
                gaps={k:sum(v['V']>v[k]for v in a)for k in names},
                F_beats_J=sum(v['F']>v['J'] for v in a),J_beats_F=sum(v['J']>v['F'] for v in a),
                wait_share=(sums['wait']-F)/gap if gap>1e-9 else None,
                safe_share=(sums['safe']-F)/gap if gap>1e-9 else None,
                fixed_share=(F-K)/(V-K) if V-K>1e-9 else None)

def run(d,n):
    d.mkdir(exist_ok=True)
    games=[]; data=[]; timing=defaultdict(list); milestones=[];trials=[]
    sample=np.random.default_rng(404159).integers(n,size=(10000,n))
    def ci(vals):
        a=np.array(vals,dtype=float)
        return dict(mean=a.mean(),ci=np.quantile(a[sample].mean(1),[.025,.975]).tolist(),
                    positive=int((a>1e-9).sum()),negative=int((a< -1e-9).sum()))
    for i in range(n):
        rows,end,z=inputs(i)
        old=end['pieces'] if end['status']=='finish'else 241
        new=old
        f=z['first']; costs=[];extra=[]
        win=[]
        for v,tm in zip(z['windows'],z['timing'],strict=True):
            t,m,b,e,*values=v['summary']
            assert b==[0,42,14,6,24,60,120,210][m] and t==tm[0] and len(values)==len(names)
            assert v['last'] in range(-1,10)and (v['last']==9)==v['hit']
            w=dict(game=i,t=t,pool=m,worlds=b,e=e,**dict(zip(names,values)),hit=int(v['hit']),
                   last=v['last'],wins=v['wins'],word=v['test'],status=v['status'])
            assert w['F']<=w['wait']<=w['safe']<=w['V']<=w['oracle']<=b
            assert w['K']<=min(w['F'],w['J'])
            assert w['wins'][0]<=w['wins'][3]and w['wins'][0]<=w['wins'][4]
            win.append(w)
            timing['diagnostic'].append(tm[1])
            timing['all_checks'].append(tm[2])
            if not f or t+3<=f['t']:
                timing['online_checks'].append(tm[2])
                costs.append(tm[2])
                extra.append(tm[2]+rows[t+3]['wall_us']/1000)
        timing['with_wide'].extend(extra)
        data.extend(win)
        leaf=structural(win)['mass']
        if f:
            t=f['t'];k=f['k']
            alt=z['fork']
            new=alt['pieces'] if alt['status']=='finish'else 241
            tw=arrival([v['observation']for v in rows[t:]],100-end['cleared'])
            tc=arrival([v[0]for v in alt['trace']],alt['remaining'])
            assert tc[k-1]==len(f['keys'])<=6<tw[k-1]
            for j,(a,b) in enumerate(zip(tw,tc)):
                milestones.append(dict(game=i,t=t,dig=j+1,relative=j+1-k,W=a,C=b,saved=a-b))
        games.append(dict(game=i,windows=len(win),W=old,C=new,saved=old-new,
                          active=int(bool(f)),t=f['t']if f else None,k=f['k']if f else None,
                          checks=len(costs),check_ms=sum(costs),**leaf))
    write(d,'games',games)
    write(d,'milestones',milestones)
    write(d,'windows',[{**r,'wins':''.join(map(str,r['wins']))}for r in data])
    outcome=ci([v['saved']for v in games])
    total=structural(data)
    contrasts={a+'-'+b:ci([v[a]-v[b]for v in games])for a,b in
               [('F','J'),('V','F'),('V','J'),('F','K'),('V','K'),('V','wide1'),('V','fixed3'),
                ('V','fixed2'),('oracle','V'),('V','safe'),('V','wait'),('wait','F'),('safe','F')]}
    def phase(m):return structural([v for v in data if v['pool']==m])
    def point(offset):
        a=[v for v in milestones if v['relative']==offset]
        return dict(n=len(a),W=mean(v['W']for v in a),C=mean(v['C']for v in a),
                    saved=mean(v['saved']for v in a),wins=sum(v['saved']>0 for v in a),
                    losses=sum(v['saved']<0 for v in a))
    result=dict(n=n,contrasts=contrasts,total=total,phase={m:phase(m)for m in range(1,8)},
                W=summarize([v['W']for v in games]),C=summarize([v['C']for v in games]),
                saved=outcome,activated=sum(v['active']for v in games),
                selected_saved=mean(v['saved'] for v in games if v['active']),
                milestones={j:point(j) for j in range(-3,13)},
                clocks={k:clock(x)for k,x in timing.items()},avg_ms=mean(v['check_ms']for v in games))
    (d/'summary.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps([contrasts['F-J'],outcome,result['activated'],total['windows']]))
if __name__=='__main__':run(Path(sys.argv[1]),int(sys.argv[2]) if len(sys.argv)>2 else 64)
