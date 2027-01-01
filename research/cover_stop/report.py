"""Paired diagnostics. The independent unit is the start."""
from records import games,emit
import json,sys
import numpy as np
from pathlib import Path
from scipy.stats import binomtest

target=Path(sys.argv[1])
data=json.load(open('results/bench.json'))
timings=iter(data)
starts=[]
windows=[]
flags='viable tight conflict hidden disjoint later banLoss banFlip lowerLoss upperLoose resolve uncertain'.split()
modes=['reference','plain','fast','choose']
delays=['delay'+str(j) for j in range(1,6)]
for i,end,obs,queries in games():
    local=[]
    for row in queries:
        a,b=row['joint'],row['choice']
        t,g,u=a['t'],a['g'],a['unit']
        tm=next(timings)
        assert (tm['i'],tm['t'])==(i,t)
        v=list(map(max,zip(*(x for k,x in a['head']))))if a['head']else [0]*(g+4)
        early,base,full,_,*wait=v
        lo=dict(b['head']+b['refined'])
        lower=max([0]+[x[2] for x in lo.values()])
        upper=max([0]+[x[3] for x in lo.values()])
        now=early+full
        assert early<=base<=lower<=full<=upper<=u
        assert all(y<=x for x,y in zip([now]+wait,wait))and full<=wait[-1]
        best=lambda j:{k for k,x in a['head'] if x[j]==v[j]}
        assert (wait[0]<now)==bool(full and not best(0)&best(2))
        if full:assert b['move']in best(2)
        else:assert b['move']is None
        # The last observed disclosure value is also attainable without a clock.
        w=wait+[wait[-1]]*(5-g)
        f=dict(i=i,t=t,g=g,unit=u,early=early,base=base,low=lower,late=full,high=upper,
            now=now,**{'at'+str(j+1):x for j,x in enumerate(w)},
            move=b['move'],options=len(a['head']),nRefined=len(b['refined']),
            viable=full>0,tight=early>0,conflict=now>wait[-1],
            hidden=now==wait[0]>wait[-1],disjoint=now>wait[0],later=wait[0]>wait[-1],
            banLoss=base<full,banFlip=bool(full and not best(1)&best(2)),lowerLoss=lower<full,
            upperLoose=upper>full,resolve=bool(b['refined']),uncertain=lower<upper,
            **{k:(now-s)/(2*u)for k,s in zip(delays,w)},
            **{k:tm[k] for k in modes})
        for k in flags:f[k]=int(f[k])
        local.append(f)
    windows.extend(local)
    score=end['pieces']if end['status']=='finish'else 241
    starts.append(dict(i=i,seed=end['seed'],status=end['status'],score=score,n=len(local),
       **{k:sum(v[k]for v in local)for k in flags+delays+modes}))
assert next(timings,None)is None
emit(target/'starts.csv',starts)
emit(target/'windows.csv',windows)
N=len(starts)
def arr(k,source=starts):
    return np.array([r[k]for r in source])
idx=np.random.default_rng(439440).integers(N,size=(10000,N))
def ci(v):return np.quantile(v,[.025,.975]).tolist()
def describe(k):
    x=arr(k)
    n=int(sum(x>0))
    return dict(windows=int(sum(x)),starts=n,ci=list(binomtest(n,N).proportion_ci()))
def dist(x):
    return dict(sum=float(x.sum()),mean=float(x.mean()),q=np.quantile(x,[.5,.95,.99,1]).tolist(),
      over250=int(sum(x>250)))
def estimate(x):
    return dict(mean=float(x.mean()),sum=float(x.sum()),ci=ci(x[idx].mean(axis=1)))
def ratio(a,b):
    x,y=arr(a),arr(b)
    return dict(ratio=x.sum()/y.sum(),ci=ci(x[idx].sum(axis=1)/y[idx].sum(axis=1)))
score=arr('score')
def wide():
    return dict(mean=score.mean(),median=np.median(score),best=int(score.min()),failures=int(sum(score==241)),
      hits={k:int(sum(score<=k))for k in [175,170,165,159,156]},zero95=1-.05**(1/N))
def costs(k):
    return dict(query=dist(arr(k,windows)),game=dist(arr(k)),serialMs=score.mean()*250+arr(k).mean())
print(json.dumps(dict(n=N,windows=len(windows),wide=wide(),
    effects={k:describe(k) for k in flags},
    delay={k:estimate(arr(k)) for k in delays},
    total={k:float((arr(k,windows)/arr('unit',windows)).sum())for k in ('early','base','low','late','high')},
    costs={k:costs(k) for k in modes},fastOverChoose=ratio('fast','choose'),
    plainOverFast=ratio('plain','fast'),referenceOverFast=ratio('reference','fast'),
    checks={k:{j:sum(x[k][j]for x in data) for j in ['checks','tests','preps']}for k in ['eager','optimized']},
    baselineMs=score.mean()*250),indent=2))
