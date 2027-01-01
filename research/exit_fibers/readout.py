"""The evidence includes every unfiltered Wide tape and every public evaluation."""
import json,gzip,csv
from pathlib import Path
from collections import Counter
from statistics import mean,median
import numpy as np
from scipy.stats import binomtest
import sys
src=Path('blind')
def game(i,folder=src):
    *tr,end=map(json.loads,gzip.open(folder/f'{i:02}.jsonl.gz'))
    if folder!=src:return tr,end,None
    qs=json.load(gzip.open(src/f'{i:02}.json.gz'))
    times=[r['observation']['locked'] for r in tr if r['decision']['action']=='play'
      and (o:=r['observation'])['hold']and 3<=o['garbage_rows']<=5 and o['remaining']>=10
      and o['locked']+o['garbage_rows']+3<=240]
    assert times==[v['t']for v in qs]
    assert end['strategy']=='wide' and end['source']=='reject' and end['bound']is None and end['limit']==240
    return tr,end,qs

def allgames():
    seeds=json.load(open(src/'draw.json'))['seeds']
    assert len(seeds)==len(set(seeds))==192
    for i,s in enumerate(seeds):
        tr,end,qs=game(i)
        assert end['seed']==s
        yield i,tr,end,qs

def write(file,rows):
    with file.open('w')as f:
        w=csv.DictWriter(f,rows[0].keys(),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

def time_stats(v):
    return dict(n=len(v),avg=mean(v),q=np.quantile(v,[.5,.95,.99,1]).tolist(),over250=sum(a>250 for a in v))

def labels(r):
    return next(k for k in range(1,10)if r['k'+str(k)]==r['full'])

def metric(i,v):
    u=v['unit']
    moves={k:{m for m,z in v['head']if z[k]==v[k]}for k in ['k1','k2','full']}
    out=dict(i=i,t=v['t'],g=v['g'],unit=u,k=labels(v),
        **{k:v[k]for k in names},geo=v['geo'],dp=v['dp'],total=v['geo']+v['dp'],
        visits=v['visits'],paths=v['paths'],entries=len(v['items']),moves=len(v['head']),
        contexts=sum(v['hist']),pairs=len(v['edges']))
    for k in ['k1','k2']:
        out[k+'Diff']=int(moves[k]!=moves['full'])
        out[k+'Disjoint']=int(bool(v['full'])and not moves[k]&moves['full'])
        out[k+'BadTie']=int(bool(moves[k]-moves['full']))
    return out

names=['full','k1','half','fit','cut']+['k'+str(i)for i in range(2,10)]
def collect(folder):
    windows=[]
    starts=[]
    costs=[]
    tally=np.zeros(512)
    pairs={}
    hist=Counter()
    for i,tr,end,qs in allgames():
        group=[metric(i,v)for v in qs]
        for v in qs:
            if v['full']:
                tally+=np.array(v['fixed'])/v['unit']
                assert v['fixed'][227]==v['fit']and v['fixed'][31]==v['half']
            for m in v['edges']:
                pairs.setdefault(m,[]).append((i,v['t']))
            hist.update({k:n for k,n in enumerate(v['hist'])if n})
        windows.extend(group)
        score=end['pieces'] if end['status']=='finish' else 241
        starts.append(dict(i=i,seed=end['seed'],status=end['status'],score=score,
           n=len(qs),viable=sum(bool(v['full'])for v in qs),k=max([1]+[r['k']for r in group]),
           ms=sum(r['total']for r in group),**{k:sum(r[k]/r['unit']for r in group)for k in names}))
    write(folder/'windows.csv',windows)
    write(folder/'starts.csv',starts)
    write(folder/'common.csv',[dict(mask=j,columns=''.join(str(k)for k in range(10)if j>>k&1),
         total=t)for j,t in enumerate(tally)])
    cert=[]
    for m,refs in sorted(pairs.items()):
        a,b=[k for k in range(10)if m>>k&1]
        cert.append(dict(left=a,right=b,windows=len(refs),starts=len({i for i,t in refs}),
                         firstI=refs[0][0],firstT=refs[0][1]))
    write(folder/'pairs.csv',cert)
    n=len(starts)
    totals={k:sum(v[k]for v in starts)for k in names}
    diff=totals['full']-totals['k1']
    rng=np.random.default_rng(43710).integers(n,size=(10000,n))
    def estimate(a,b):
        x=np.array([s[a]-s[b]for s in starts])
        return dict(avg=float(x.mean()),ci=np.quantile(x[rng].mean(axis=1),[.025,.975]).tolist(),
             pos=int(sum(x>0)),neg=int(sum(x<0)))
    def count(test):
        group=[v for v in windows if test(v)]
        j=len(set(v['i']for v in group))
        return dict(windows=len(group),starts=j,ci=list(binomtest(j,n).proportion_ci()))
    rates={k:dict(total=totals[k],recovered=(totals[k]-totals['k1'])/diff,loss=count(lambda r:r[k]<r['full']))for k in names}
    flip={k:count(lambda v:v[k]) for k in windows[0] if k.endswith(('Diff','Disjoint','BadTie'))}
    sx=[v['score']for v in starts]
    cost={k:time_stats([r[k]for r in windows])for k in ('geo','dp','total')}
    cost['perGame']=time_stats([r['ms']for r in starts])
    summary=dict(n=n,primary=estimate('k2','fit'),adaptiveOverCut=estimate('k2','cut'),
      fullOverNone=estimate('full','k1'),windows=len(windows),viable=count(lambda r:r['full']),
      moves=sum(v['moves']for v in windows),visits=sum(v['visits']for v in windows),
      paths=sum(v['paths']for v in windows),entries=sum(v['entries']for v in windows),contexts=hist,
      pairs=len(cert),bestFixed=int(np.argmax(tally)),fixedValue=float(max(tally)),rates=rates,
      flips=flip,cost=cost,wide=dict(mean=mean(sx),median=median(sx),best=min(sx),
      failures=sx.count(241),hits={k:sum(a<=k for a in sx)for k in (175,170,165,159,156)},
      zero95=1-.05**(1/n),wideMs=250*mean(sx),serialMs=250*mean(sx)+cost['perGame']['avg']))
    print(json.dumps(summary,indent=2))
if __name__=='__main__':collect(Path(sys.argv[1]))
