"""Whole-start summaries, including starts without any positive query."""
import csv,gzip,json,sys
from pathlib import Path
from statistics import NormalDist
from collections import Counter
import numpy as np

s,dest=map(Path,sys.argv[1:])
def load(f):return [json.loads(x)for x in gzip.open(s/f)]
def wilson(k,n):
    z=NormalDist().inv_cdf(.975)
    mid=(k+z*z/2)/(n+z*z)
    rad=z*(k*(1-k/n)+z*z/4)**.5/(n+z*z)
    return [max(0.,mid-rad),min(1.,mid+rad)]

games=list(csv.DictReader((s/'games.csv').open()))
n=len(games)
assert n==128 and [int(v['i'])for v in games]==list(range(n))
score=[int(z['pieces']) if z['status']=='finish' else 241 for z in games]
rows=[dict(i=i,pieces=score[i],queries=0)for i in range(n)]
q=load('queries.gz')
for v in q:rows[v['i']]['queries']+=1
m=load('menus.gz')
assert [(x['i'],x['t'])for x in m]==[(x['i'],x['t'])for x in q if x['menu']]
extra={(x['i'],x['t'],x['kind']):x for x in load('full.gz')}
spent=json.loads((s/'selection.json').read_bytes())
assert [x[:2]for x in spent]==[[x['i'],x['t']]for x in m]
clock={(i,t):a for i,t,a,_ in spent}
times=json.loads((s/'times.json').read_bytes())
assert [x[:2]for x in times]==[[x['i'],x['t']]for x in q]
def timing(v):return dict(n=len(v),sum_us=sum(v),q_us=np.quantile(v,[.5,.95,.99,1]).tolist(),
                          over250ms=sum(t>250000 for t in v))
latency=dict(selection=timing(list(clock.values())),build_loss=timing([a+b for i,t,a,b,c in times]),
             combined=timing([a+b+clock.get((i,t),0) for i,t,a,b,c in times]))
panel=dict(mean=sum(score)/n,best=min(score),failed=score.count(241),zero=1-.05**(1/n),
           hits={k:sum(v<=k for v in score)for k in [156,159,165,170,175]})
report=dict(n=n,queries=len(q),baseline=panel,latency=latency)
draws=np.random.default_rng(31405).integers(n,size=(10000,n))
for kind in ['both','S']:
    tags='positive single multi reduced fallback collective no_private'.split()
    fields=tags+'moves kept pair mandatory multi_event'.split()
    for v in rows:v.update({kind+'_'+k:0 for k in fields})
    lengths=Counter()
    for board in m:
        i,t=board['i'],board['t']
        def add(k,c=1):rows[i][kind+'_'+k]+=c
        a=board[kind]
        if not a['keys']:continue
        add('positive')
        if len(a['keys'])==1:
            add('single')
            continue
        add('multi')
        b=extra.pop((i,t,kind))
        assert a['keys']==b['keys'] and len(a['menu'])==len(b['menu'])
        add('moves',len(a['keys']))
        add('kept',len(a['menu']))
        add('pair',b['pair'])
        add('fallback',int(a['route']=='diagram'))
        add('reduced',int(len(a['menu'])<len(a['keys'])))
        add('collective',int(len(a['menu'])<b['pair']))
        w=[len(c['q']) for c in b['constraints'] if len(c['arms'])==1]
        lengths.update(w)
        add('mandatory',len(w))
        add('multi_event',sum(j>=2 for j in w))
        add('no_private',int(any(j>=2 for j in w)))
    def vals(k):return [v[kind+'_'+k]for v in rows]
    def count(k):
        arr=vals(k)
        c=sum(x>0 for x in arr)
        return dict(positions=sum(arr),starts=c,rate=c/n,ci=wilson(c,n))
    a,b=[np.array(vals(k))[draws].sum(1)for k in ['kept','moves']]
    summary=dict(events={k:count(k)for k in tags},actions={k:sum(vals(k))for k in fields if k not in tags},
                 length=dict(sorted(lengths.items())),direct=sum(vals('multi'))-sum(vals('fallback')),
                 ratio=sum(vals('kept'))/sum(vals('moves')),replicates=int(sum(b>0)),
                 ci=np.quantile(a[b>0]/b[b>0],[.025,.975]).tolist())
    report[kind]=summary
assert not extra
report['primary']=report['both']['events']['no_private']
with (dest/'counts.csv').open('w',newline='')as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
(dest/'report.json').write_text(json.dumps(report,indent=1)+'\n')
print(json.dumps(report))
