"""Summary tables. Count starts rather than treating windows as independent trials."""
import json,sys,csv,gzip
from pathlib import Path
from collections import Counter
import numpy as np
from scipy.stats import binomtest
from records import emit,games

folder=Path(sys.argv[1])
data=map(json.loads,gzip.open(folder/'scores.jsonl.gz'))
times=csv.DictReader(open('results/bench.csv'))
flags='viable tight nominal robust hidden pairs higher dualLoss moreA moreK trade dualTrade unknown dualUnknown'.split()
costs='pathsMs looseMs bothMs totalMs'.split()
counts='moves a b aHigh bHigh'.split()
windows=[]
starts=[]
for i,end,obs,trials in games():
    local=[]
    for t in trials:
        v=next(data)
        tm=next(times)
        assert (i,t['t'])==(v['i'],v['t'])==(int(tm['i']),int(tm['t']))
        n=len(t['head'])
        a,b=v['loose'],v['both']
        nominal=t['best'][6]>t['best'][5]
        x=int(a is None)
        y=int(b is None)
        a,b=a or {},b or {}
        def values(z):
            return [z.get(k,0)for k in ['a','k','joint']]+[len(z.get('witness',[]))]
        l,k,m,w=values(a)
        u,h,j,d=values(b)
        assert (not nominal or w or x)and (not (w and b)or d)
        if a and b:assert l<=u and k<=h
        row=dict(i=i,t=v['t'],g=t['g'],unit=v['unit'],paths=v['paths'],entries=v['entries'],
                 full=t['best'][6],wordR=t['best'][5],moves=n,
                 viable=n>0,tight=t['best'][0]>0,nominal=nominal,robust=w>0,hidden=w>0 and not nominal,
                 pairs=w==2,higher=w>=3,dualLoss=d>0,moreA=u>l and not x,moreK=h>k and not x,
                 trade=m>k,dualTrade=j>h,unknown=x,dualUnknown=y,
                 a=l+x,b=u+y,aHigh=n if x else l,bHigh=n if y else u,
                 k=k,bothK=h,joint=m,bothJoint=j,size=w,bothSize=d,
                 nodes=a.get('nodes',0),bothNodes=b.get('nodes',0),
                 **{c:float(tm[c])for c in costs[:-1]})
        row['totalMs']=sum(row[c]for c in costs[:-1])
        for f in flags:row[f]=int(row[f])
        local.append(row)
    windows.extend(local)
    score=end['pieces'] if end['status']=='finish'else 241
    starts.append(dict(i=i,seed=end['seed'],status=end['status'],score=score,n=len(local),
        primaryHigh=int(any(v['hidden']or(v['unknown']and not v['nominal'])for v in local)),
        **{c:sum(v[c]for v in local) for c in flags+costs+counts}))
assert next(data,None)is next(times,None)is None
emit(folder/'windows.csv',windows)
emit(folder/'starts.csv',starts)
N=len(starts)
def arr(k,src=starts):return np.array([v[k]for v in src])
def ci(n):return list(binomtest(n,N).proportion_ci())
def describe(k):
    n=int(sum(arr(k)>0))
    return dict(windows=int(sum(arr(k))),starts=n,ci=ci(n))
idx=np.random.default_rng(44801).integers(N,size=(10000,N))
def ratio(k):
    x,y=arr(k),arr('moves')
    b=x[idx].sum(axis=1)/y[idx].sum(axis=1)
    return dict(total=int(x.sum()),fraction=x.sum()/y.sum(),ci=np.quantile(b,[.025,.975]).tolist())
def dist(x):
    return dict(sum=x.sum(),mean=x.mean(),q=np.quantile(x,[.5,.95,.99,1]).tolist(),over250=int(sum(x>250)))
score=arr('score')
wide=dict(mean=score.mean(),median=np.median(score),best=int(score.min()),failures=int(sum(score==241)),
    hits={k:int(sum(score<=k))for k in [175,170,165,159,156]},zero95=1-.05**(1/N))
serial=250*score.mean()+arr('totalMs').mean()
print(json.dumps(dict(n=N,windows=len(windows),wide=wide,
   events={k:describe(k)for k in flags},primaryHigh=int(sum(arr('primaryHigh'))),
   productive=int(sum(arr('moves'))),retain={k:ratio(k)for k in counts[1:]},
   distribution={k:Counter(r[k]for r in windows if r['viable']and not (r['unknown']or r['dualUnknown']))
                 for k in ['a','b','k','bothK','joint','bothJoint','size','bothSize']},
   baselineMs=250*score.mean(),baselinePerHour=14400/score.mean(),serialMs=serial,serialPerHour=3600000/serial,
   cost={k:dict(query=dist(arr(k,windows)),start=dist(arr(k)))for k in costs}),indent=2))
