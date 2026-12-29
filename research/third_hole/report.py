"""Whole-start summaries, including starts without any positive query."""
import csv,gzip,json,sys
from pathlib import Path
from statistics import NormalDist
import numpy as np

s=Path(sys.argv[1])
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
def read(f):return json.loads((s/(f+'.json')).read_bytes())
def index(v):return v['i'],v['t']
def timing(v):
    return dict(n=len(v),sum_us=sum(v),q_us=np.quantile(v,[.5,.95,.99,1]).tolist(),
                over250ms=sum(t>250000 for t in v))

v=load('values.gz')
equal={index(z):z for z in read('equiv')}
assert [index(x)for x in v]==[index(x)for x in m if len(x['S']['keys'])>1]
bykey={index(z):z for z in q}
for z in m:rows[z['i']]['queries_with_R']=rows[z['i']].get('queries_with_R',0)+1
for a in rows:a.setdefault('queries_with_R',0)
assert read('checked')==dict(positions=len(v),actions=sum(len(z['output'])for z in v))
metrics=['extended','positive','unforced','unforcedS','excluded','dominated','flip','priorCost',
         'overlapCost','menuCost','wideOptimal','wideMiss','wideZero','equivalent','different','crosses','covers']
for a in rows:a.update(dict.fromkeys(metrics,0))
for z in v:
    a=rows[z['i']]
    ok=z['best']>0
    eq=equal.get(index(z),{})
    z.update(extended=True,positive=ok,overlapCost=z['priorCost'] and not z['flip'],
             menuCost=z['kept']<z['best'],wideOptimal=ok and z['wide']==z['best'],
             wideMiss=z['wide']<z['best'],wideZero=ok and not z['wide'],
             equivalent=bool(eq),**{k:eq.get(k,False)for k in ['different','crosses','covers']})
    for k in metrics:a[k]+=int(z[k])
def counts(k):
    games=sum(a[k]>0 for a in rows)
    return dict(positions=sum(a[k]for a in rows),games=games,wilson95=wilson(games,n))

ext=read('clocks')
base=read('times')
assert [x[:2]for x in ext]==[list(index(x))for x in v]
assert [x[:2]for x in base]==[list(index(x))for x in q]
times={(i,t):c+d for i,t,c,d,_ in base}
latency=dict(extension=timing([x for i,t,x in ext]),
             combined=timing([x+times[i,t] for i,t,x in ext]))
host=dict(n=n,mean=sum(score)/n,best=min(score),failures=score.count(241),
          hits={k:sum(j<=k for j in score)for k in [156,159,165,170,175]},
          zero_upper95=1-.05**(1/n))
summary=dict(host=host,counts={k:counts(k)for k in ['queries','queries_with_R']+metrics},latency=latency,
             cases=[dict(i=z['i'],t=z['t'],g=bykey[index(z)]['o']['g'],best=z['best'],unit=z['unit'],
                         kept=z['kept'],wide=z['wide'],groups=equal.get(index(z),{}).get('groups',[]))
                    for z in v if z['unforced']])
with (s/'counts.csv').open('w')as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
(s/'report.json').write_text(json.dumps(summary,indent=2)+'\n')
print(host,latency)
for k,z in summary['counts'].items():print(k,z['positions'],z['games'],*[round(x*100,2)for x in z['wilson95']])
