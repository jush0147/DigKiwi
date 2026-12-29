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
def read(f):return json.loads((s/(f+'.json')).read_bytes())
def index(v):return v['i'],v['t']
def timing(v):
    return dict(n=len(v),sum_us=sum(v),q_us=np.quantile(v,[.5,.95,.99,1]).tolist(),
                over250ms=sum(t>250000 for t in v))

v=load('values.gz')
def flags(z):
    a,x,t,b=z['scores']
    arms=list(z['arms'].values())
    assert [max([0]+[v[k]for v in arms])for k in range(4)]==[a,x,t,b]
    common=any(v[3]==b and v[0]==a for v in arms)
    stable=all(v[3]==b for v in arms if v[0]==a)
    if b:assert a>0
    return dict(positive=b>0,gain=b>a,overlap=b>a and common,disjoint=b>a and not common,
                preserved=b>a and stable,ambiguous=b>a and common and not stable,
                letter=x>a,hole=t>a,extra_letter=b>t,extra_hole=b>x,
                letter_better=x>t,hole_better=t>x,
                complement=a+b>x+t,redundant=a+b<x+t,pure=b>a==x==t)
metrics=list(flags(v[0]))
for r in rows:r.update(dict.fromkeys(metrics,0),gain_mean=0.)
for z in v:
    a,x,t,b=z['scores']
    r=rows[z['i']]
    r['queries']+=1
    for k,q in flags(z).items():r[k]+=int(q)
    r['gain_mean']+=(b-a)/z['unit']
for r in rows:r['gain_mean']/=max(1,r['queries'])
def counts(k):
    games=sum(a[k]>0 for a in rows)
    return dict(positions=sum(a[k]for a in rows),games=games,wilson95=wilson(games,n))
g=np.array([r['gain_mean']for r in rows])
ids=np.random.default_rng(321159).integers(0,n,size=(10000,n))
gain=dict(mean=float(g.mean()),ci95=np.quantile(g[ids].mean(axis=1),[.025,.975]).tolist())
times=read('times')
assert [x[:2]for x in times]==[list(index(x))for x in v]
latency={k:timing([x[j]for x in times]) for j,k in enumerate(['new','prior','all_four'],2)}
latency['ratio']=latency['prior']['sum_us']/latency['new']['sum_us']
latency['multi_S']={k:timing([x[j]for x,z in zip(times,v)if len(z['arms'])>1])for j,k in enumerate(['new','prior'],2)}
host=dict(n=n,mean=sum(score)/n,best=min(score),failures=score.count(241),
          hits={k:sum(j<=k for j in score)for k in [156,159,165,170,175]},
          zero_upper95=1-.05**(1/n))
effort={k:{j:sum(z[k].get(j,0)for z in v) for j in ['visits','rows','tests','prep','preps']}for k in ['old','stats']}
summary=dict(host=host,counts={k:counts(k)for k in ['queries']+metrics},gain=gain,latency=latency,
             effort=effort,moves=sum(len(z['arms'])for z in v),
             disjoint=[z for z in v if flags(z)['disjoint']])
with (s/'counts.csv').open('w')as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
(s/'report.json').write_text(json.dumps(summary,indent=2)+'\n')
print(host,gain,latency)
for k,z in summary['counts'].items():print(k,z['positions'],z['games'],*[round(x*100,2)for x in z['wilson95']])
