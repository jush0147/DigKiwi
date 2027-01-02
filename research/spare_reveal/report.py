"""Registered contrasts and the exploratory delay curve. Cluster by whole start."""
from records import games,emit
from pathlib import Path
from scipy.stats import binomtest
import numpy as np
import csv,json,sys

out=Path(sys.argv[1])
tm=csv.DictReader(open('results/bench.csv'))
delay=csv.DictReader(open(out/'delay.csv'))
starts=[]
windows=[]
groups=np.zeros(5,dtype=int)
columns='early pass r holes word wordR full passJoint joint k1 k2 k3 k4 k5'.split()
diffs='spare combined hole letter R S letterFirst Rfirst Sfirst interaction immediate k2loss k3loss k4loss step1 step2 step3 step4'.split()
flags='viable tight hasHole hasLetter hasBothLoss hasR hasS firstReply need3 need4 need5 synergy substitute conflictBefore conflictNow created removed laterOnly'.split()
controls=[1,2,3,4,5,9,10,11,12]
flags+=[columns[j]+name for j in controls for name in ('Change','Disjoint','ToPrep','ToDig')]
for i,end,obs,queries in games():
    local=[]
    for z in queries:
        t,g,u=z['t'],z['g'],z['unit']
        groups+=z['stats']['groups']
        a=next(tm)
        curve=next(delay)
        for row in (a,curve):assert (int(row['i']),int(row['t']))==(i,t)
        d=[int(curve[f'd{j}'])for j in range(5)]
        b=z['best']
        e,p,r,h,w,x,l,c,j,k1,k2,k3,k4,k5=b
        assert (d[0],d[1],d[-1])==(l,k1,p) and u==int(curve['unit'])
        interaction=l-h-w+p
        before,now=e+p>c,e+l>j
        f=dict(i=i,t=t,g=g,unit=u,options=len(z['head']),**dict(zip(columns,b)),
               reference=float(a['reference']),jointMs=float(a['joint']))
        f.update(zip(diffs,[v/u for v in [l-e,l-p,l-w,l-h,x-w,l-x,w-p,r-p,h-r,interaction,
                     l-k1,l-k2,l-k3,l-k4,*[a-b for a,b in zip(d,d[1:])]]]))
        f.update(viable=l>0,tight=e>0,hasHole=l>w,hasLetter=l>h,hasBothLoss=l>p,hasR=x>w,hasS=l>x,
                 firstReply=l>k1,need3=l>k2,need4=l>k3,need5=l>k4,synergy=interaction>0,
                 substitute=interaction<0,conflictBefore=before,conflictNow=now,created=now and not before,
                 removed=before and not now,laterOnly=l==k1>p)
        # If both scores are zero, all legal moves tie. A zero score on one
        # side also imposes no restriction. Check separately to count changes.
        def opt(k):return {m for m,v in z['head']if v[k]==b[k]}
        full=opt(6)
        for k in controls:
            assert (b[k]>0)==(l>0)
            other=opt(k)
            name=columns[k]
            f[name+'Change']=full!=other
            f[name+'Disjoint']=l>0 and not full&other
            f[name+'ToPrep']=l>0 and all(m&31 for m in full) and all(not(m&31)for m in other)
            f[name+'ToDig']=l>0 and all(not(m&31)for m in full) and all(m&31 for m in other)
        for key in flags:f[key]=int(f[key])
        local.append(f)
    windows.extend(local)
    score=end['pieces'] if end['status']=='finish'else 241
    starts.append(dict(i=i,seed=end['seed'],status=end['status'],score=score,n=len(local),
            **{k:sum(v[k]for v in local)for k in flags+diffs+['jointMs','reference']}))
assert next(tm,None)is next(delay,None)is None
emit(out/'starts.csv',starts)
emit(out/'windows.csv',windows)
N=len(starts)
def arr(k,rows=starts):return np.array([r[k]for r in rows])
def ci(n):return list(binomtest(n,N).proportion_ci())
idx=np.random.default_rng(44102).integers(N,size=(10000,N))
def desc(k):
    v=arr(k)
    n=int(sum(v>0))
    return dict(windows=int(sum(v)),starts=n,ci=ci(n))
def interval(x):return np.quantile(x,[.025,.975]).tolist()
def effect(k):
    x=arr(k)
    return dict(mean=x.mean(),sum=x.sum(),ci=interval(x[idx].mean(axis=1)))
def share(k):
    x,y=arr(k),arr('spare')
    return dict(ratio=x.sum()/y.sum(),ci=interval(x[idx].sum(axis=1)/y[idx].sum(axis=1)))
def dist(x):
    return dict(sum=x.sum(),mean=x.mean(),q=np.quantile(x,[.5,.95,.99,1]).tolist(),over250=int(sum(x>250)))
score=arr('score')
def costs(k):
    ms=score.mean()*250+arr(k).mean()
    return dict(query=dist(arr(k,windows)),game=dist(arr(k)),serialMs=ms,perHour=3_600_000/ms)
wide=dict(mean=score.mean(),median=np.median(score),best=int(score.min()),failures=int(sum(score==241)),
    hits={k:int(sum(score<=k))for k in [175,170,165,159,156]},zero95=1-.05**(1/N))
print(json.dumps(dict(n=N,windows=len(windows),wide=wide,menus=groups.tolist(),
    events={k:desc(k)for k in flags},effects={k:effect(k)for k in diffs},
    share={k:share(k)for k in ['combined','hole','letter','R','S','immediate']},
    total={k:float((arr(k,windows)/arr('unit',windows)).sum())for k in columns},
    baselineMs=score.mean()*250,baselinePerHour=14400/score.mean(),
    timing={k:costs(k) for k in ('reference','jointMs')}),indent=2))
