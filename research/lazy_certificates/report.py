"""Frozen outcomes and paired clocks. Aggregate over whole starts."""
from collections import Counter
import csv,gzip,json,sys
from pathlib import Path
from statistics import NormalDist
import numpy as np

d=Path(sys.argv[1])
def load(name):return json.loads((d/(name+'.json')).read_bytes())
v=list(map(json.loads,gzip.open(d/'values.gz')))
t=load('times')
games=list(csv.DictReader((d/'games.csv').open()))
n=len(games)
assert n==128 and [int(x['i'])for x in games]==list(range(n))
assert [g['seed']for g in games]==load('draw')['seeds']
assert [x[:2]for x in t]==[[r['i'],r['t']]for r in v]
score=[int(g['pieces']) if g['status']=='finish' else 241 for g in games]
host=dict(n=n,mean=sum(score)/n,best=min(score),failures=score.count(241),
          hits={i:sum(s<=i for s in score)for i in (156,159,165,170,175)},
          zero_upper95=1-.05**(1/n))
def wilson(h):
    z=NormalDist().inv_cdf(.975)
    m=(h+z*z/2)/(n+z*z)
    a=z*(h*(1-h/n)+z*z/4)**.5/(n+z*z)
    return [max(0.,m-a),min(1.,m+a)]

def size(r):return len(r['full'].get('costs',{}))
def flags(r):
    s=r.get('test',{})
    m=r.get('minimax',{})
    flex=s.get('flex')
    win=m.get('regret')
    unknown='test'in r and flex is None
    improved=win is not None and flex is not None and win<max(flex,0)
    return dict(positive=size(r)>0,multi=size(r)>1,primary=bool(s.get('pair')),
        unresolved=unknown,fixed_loss=s.get('fixed',0)>0,
        flex_loss=flex is not None and flex>0,
        flex_only=flex is not None and flex<=0<s['fixed'],
        universal=s.get('universal') is True,fixed_all=s.get('fixedAll',False),
        requires_choice=s.get('universal') is True and not s['fixedAll'],
        universal_unknown='test' in r and s['universal'] is None,
        minimax_better=improved,nominal_sacrifice=improved and r['full']['costs'][m['move']]<s['base'],
        minimax_unknown='test'in r and win is None,
        different_tie=r['lazy']['move']!=r['full']['move'])
metrics=list(flags(v[0]))
rows=[dict(i=i,pieces=p,queries=0,lazy_us=0,full_us=0,**dict.fromkeys(metrics,0)) for i,p in enumerate(score)]
for z,(_,_,x,y)in zip(v,t):
    r=rows[z['i']]
    r['queries']+=1
    r['lazy_us']+=x
    r['full_us']+=y
    for k,b in flags(z).items():r[k]+=int(b)
def counts(k):
    h=sum(r[k]>0 for r in rows)
    return dict(queries=sum(r[k]for r in rows),starts=h,wilson95=wilson(h))

def timings(indices):
    def profile(k,j):
        a=[t[i][j]for i in indices]
        return dict(us=sum(a),quantiles=np.quantile(a,[.5,.95,.99,1]).tolist(),over250=sum(x>250000 for x in a),
                    work={name:sum(v[i][k]['stats'].get(name,0)for i in indices)
                          for name in ['exits','visits','tests','preps','terminals','caps']})
    x,y=profile('lazy',2),profile('full',3)
    return dict(n=len(indices),lazy=x,full=y,ratio=y['us']/x['us'])

ids=np.random.default_rng(329156).integers(n,size=(10000,n))
def resample(k):return np.array([r[k+'_us']for r in rows])[ids].sum(axis=1)
ci=np.quantile(resample('full')/resample('lazy'),[.025,.975]).tolist()
latency={'all':timings(range(len(t)))}
for j,name in enumerate(['zero','single','multi']):
    latency[name]=timings([i for i,r in enumerate(v)if min(2,size(r))==j])
methods=Counter(r['lazy']['method']for r in v)
pairs=[p for r in v if 'test'in r for p in r['test']['rows'].values()]
assert all(r['test']['flex'] is None or r['test']['flex']<=r['test']['fixed']for r in v if 'test' in r)
assert all(r['test']['flex'] is None or r['minimax']['results'][r['test']['first']]==max(r['test']['flex'],0)
           for r in v if 'test'in r)
extra=sum(bool(r['unresolved'])and not r['primary']for r in rows)
out=dict(host=host,counts={k:counts(k) for k in ['queries']+metrics},additional_possible_starts=extra,
         latency=latency,ratio_ci95=ci,methods=methods,comparison_proofs=Counter(p['type'] for p in pairs))
(d/'report.json').write_text(json.dumps(out,indent=2)+'\n')
with (d/'counts.csv').open('w')as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
print(host,ci,methods)
for k,z in out['counts'].items():print(k,z['queries'],z['starts'],*[round(x*100,3)for x in z['wilson95']])
for k,z in latency.items():print(k,z['n'],z['ratio'],[z[p]['us']for p in ['lazy','full']])
print(latency['all'])
