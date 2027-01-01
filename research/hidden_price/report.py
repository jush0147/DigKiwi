"""Registered analysis. Integer comparisons first, probabilities for reporting."""
from game_data import games
from fractions import Fraction as F
from scipy.stats import binomtest
from pathlib import Path
from statistics import mean,median
from collections import Counter
import numpy as np
import json,csv,sys

def intersection(a,b):
    de=a[0]-b[0]
    return F(de,de+b[1]-a[1])

def supported(pairs):
    use=[]
    for j,p in enumerate(pairs):
        left=max([F(0)]+[intersection(a,p)for a in pairs[:j]])
        right=min([F(1)]+[intersection(p,b)for b in pairs[j+1:]])
        if left<=right:use.append((j,str(left),str(right)))
    return use

def metrics(i,r):
    p=r['pairs']
    a,b=p[0],p[-1]
    m=r['unit']
    disagree=len(p)>1
    firstE={k for k,_,v in r['moves']if v[0][0]==a[0]}
    firstL={k for k,_,v in r['moves']if v[-1][1]==b[1]}
    forced={k:(e,l)for k,e,l in r['earlyR']}
    for k,seen,v in r['moves']:
        assert forced[k][0]>=v[0][0] and forced[k][1]>=v[-1][1]
        if seen:assert len(v)==1 and v[0]==list(forced[k])
    c=intersection(a,b) if disagree else F(0)
    diff=[(x-a[0])*(1-c)+(y-a[1])*c for x,y in p]
    gain=max(diff)/m
    winners={tuple(q)for q,x in zip(p,diff)if x==max(diff)}
    best={k for k,_,v in r['moves']if winners.intersection(map(tuple,v))}
    u=len(p)-len(supported(p))
    return dict(i=i,t=r['t'],g=r['g'],unit=m,early=a[0],late=b[1],earlyLoss=a[0]-b[0],
        lateLoss=b[1]-a[1],size=len(p),viable=int(b[1]>0),conflict=int(disagree),
        shared=int(disagree and bool(firstE&firstL)),different=int(disagree and not firstE&firstL),
        hiddenTrade=int(any(len(v)>1 for k,_,v in r['moves'])),
        instant=sum(seen for k,seen,v in r['moves']),moves=len(r['moves']),
        cross=str(c),gap=float(gain),positive=int(gain>0),newRoot=int(gain>0 and not best&(firstE|firstL)),
        unsupported=u,below=int(u>0),forcedE=max([0]+[x for x,y in forced.values()]),
        forcedL=max([0]+[y for x,y in forced.values()]),nodes=r['stats']['visited'],ms=r['ms'])

def score(result):return result['pieces'] if result['status']=='finish' else 241
def times(a):
    return dict(n=len(a),mean=mean(a),q=np.quantile(a,[.5,.95,.99,1]).tolist(),over250=sum(x>250 for x in a))
def interval(k,n):
    return list(binomtest(k,n).proportion_ci())
def write(out,k,rows):
    with (out/(k+'.csv')).open('w')as file:
        writer=csv.DictWriter(file,rows[0].keys(),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
def compare(x,y,rng):
    diff=np.array(x)-np.array(y)
    return dict(delta=float(diff.mean()),ci=np.quantile(diff[rng].mean(1),[.025,.975]).tolist(),
                less=int(sum(diff<0)),equal=int(sum(diff==0)),more=int(sum(diff>0)))
def summarize(out):
    starts=[];windows=[];forks=[]
    for i,tr,end,data,t in games():
        local=[metrics(i,r)for r in data]
        windows.extend(local)
        old=score(end)
        start=dict(i=i,seed=end['seed'],wide=old,early=old,late=old,t=t,
                    cost=sum(r['ms']for r in data if t is None or r['t']<=t),windows=len(data))
        fields='viable conflict shared different hiddenTrade positive newRoot below'.split()
        start.update({k:sum(v[k]for v in local)for k in fields})
        starts.append(start)
        if t is None:continue
        r=next(x for x in data if x['t']==t)
        g=r['g'];left=tr[t]['observation']['remaining']
        plans=r['policies']
        arms=[x['fork'] for x in plans]
        start['early'],start['late']=map(score,arms)
        common=0
        for x,y in zip(*(v['trace']for v in arms)):
            if x[1]!=y[1]:break
            common+=1
        info=dict(i=i,t=t,g=g,common=common,unit=r['unit'])
        for name,arm in zip(['wide','early','late'],[None]+arms):
            states=[a['observation']for a in tr[t:]]if arm is None else [a[0]for a in arm['trace']]
            final=100-end['cleared'] if arm is None else arm['remaining']
            def digs(k):return left-(states[k]['remaining']if k<len(states)else final)
            if arm:
                x,y=r['pairs'][0 if name=='early' else -1]
                info.update({name+'PE':x/r['unit'],name+'PL':y/r['unit'],name+'Script':arm['script']})
            info.update({name+'E':int(digs(g+2)>g),name+'L':int(digs(g+3)>g),
                         name+'12':digs(12),name+'24':digs(24),name+'Score':start[name]})
        forks.append(info)
    assert len(starts)==128
    for name,rows in [('starts',starts),('windows',windows),('forks',forks)]:write(out,name,rows)
    stats=dict(n=len(starts),windows=len(windows),switches=len(forks),zero95=1-.05**(1/128),
        moves=sum(v['moves']for v in windows),instant=sum(v['instant']for v in windows),
        maxPoints=max(v['size']for v in windows),maxGap=max(v['gap']for v in windows),
        pointMass=sum(v['size']for v in windows if v['conflict']),
        belowPoints=sum(v['unsupported']for v in windows),
        upperE=sum(v['forcedE']>v['early']for v in windows),upperL=sum(v['forcedL']>v['late']for v in windows),
        query=times([r['ms']for r in windows]),perGame=times([r['cost']for r in starts]))
    for k in fields:
        n=sum(v[k]>0 for v in starts)
        stats[k]=dict(windows=sum(r[k]for r in windows),starts=n,exact95=interval(n,len(starts)))
    for g in [3,4,5]:
        sub=[r for r in windows if r['g']==g]
        stats[g]=dict(n=len(sub),**{k:sum(v[k]for v in sub)for k in fields})
    ids=np.random.default_rng(43217).integers(len(starts),size=(10000,len(starts)))
    codes=['wide','early','late']
    scores={k:[v[k]for v in starts]for k in codes}
    for name,x in scores.items():
        stats[name]=dict(mean=mean(x),median=median(x),best=min(x),failures=x.count(241),
            hits={k:sum(y<=k for y in x)for k in (175,170,165,159,156)},
            serialMs=250*mean(x)+(stats['perGame']['mean'] if name!='wide' else 0))
    for x,y in [('early','wide'),('late','wide'),('early','late')]:
        stats[x+'-'+y]=compare(scores[x],scores[y],ids)
    stats['conditional']={k:mean(v[k]for v in forks)for k in forks[0] if k not in ('i','t','g','unit')}
    stats['prefix']=dict(Counter(v['common'] for v in forks))
    stats['conditionalHits']={k+w:sum(v[k+w]for v in forks)for k in codes for w in 'EL'}
    print(json.dumps(stats,indent=2))
if __name__=='__main__':summarize(Path(sys.argv[1]))
