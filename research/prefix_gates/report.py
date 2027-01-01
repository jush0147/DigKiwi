"""Registered paired analysis. The resampling unit is a whole Wide start."""
import csv,json,gzip,sys
from statistics import mean,median
from pathlib import Path
import numpy as np

def stream(k):
    with gzip.open('blind/'+k+'.jsonl.gz') as f:yield from map(json.loads,f)

def games():
    seeds=json.load(open('blind/draw.json'))['seeds']
    assert len(set(seeds))==len(seeds)==96
    for i,(seed,tr,measure) in enumerate(zip(seeds,stream('wide'),stream('measure'),strict=True)):
        end=tr.pop()
        assert end['seed']==seed and end['limit']==240 and end['bound']is None
        assert end['strategy']=='wide' and end['source']=='reject'
        ok=[t for t,r in enumerate(tr) if r['decision']['action']=='play' and
            t%7==3 and t<=229 and r['observation']['hold'] and r['observation']['garbage_rows']==9]
        assert ok==[v['t']for v in measure]
        for j,v in enumerate(measure):
            o=tr[v['t']]['observation']
            assert v['t']==o['locked'] and v['reverse']==bool((i+j)%2)
            assert v['pool']==''.join(p for p in 'IOTSZJL' if p not in o['next'][-3:])
            assert set(v['choices'])=={h for h,k in v['scores'].items()if k}
            for h,r in v['choices'].items():
                assert r['best']==max(x[1]for x in v['scores'][h])
                assert r['stages']==sorted(r['stages'])
        yield i,seed,tr,end,measure

def write(d,k,items):
    with (d/(k+'.csv')).open('w') as f:
        w=csv.DictWriter(f,items[0].keys(),lineterminator='\n')
        w.writeheader()
        w.writerows(items)

def costs(v):
    z={}
    for key,x in [('full',v['full']),('staged',v['exact'][-1]),('viable',v['viable'])]:
        for k in ('nodes','tail','paths','checks','visits','bonus'):
            z[key+'_'+k]=x[k]
    z['full_ms']=v['clock']['full']
    z['staged_ms']=v['clock']['exact']
    return z

def aggregate(rows,keys):return {k:sum(v[k]for v in rows)for k in keys}
costKeys=[k+'_'+name for k in ('full','staged','viable')
          for name in ('nodes','tail','paths','checks','visits','bonus')]+['full_ms','staged_ms']
metrics=['base','k2','k3','full','lock1','lock2','lock3','patch','keep']

def analyze(d):
    starts=[];windows=[];items=[]
    for i,seed,tr,end,measure in games():
        start=dict(i=i,seed=seed,pieces=end['pieces']if end['status']=='finish'else 241,
                   windows=len(measure),feasible=0,targets=0)
        group=[]
        for v in measure:
            w=dict(i=i,t=v['t'],pool=v['pool'],reverse=int(v['reverse']),targets=len(v['choices']))
            group.append(w)
            targets=[]
            for h,r in v['choices'].items():
                a=dict(i=i,t=v['t'],h=h,roots=len(v['scores'][h]))
                a.update(zip(metrics,r['stages']+r['lock']+[r['keep']],strict=True))
                targets.append(a)
            items.extend(targets)
            start['targets']+=len(targets)
            start['feasible']+=int(bool(targets))
            for k in metrics:w[k]=max((x[k]for x in targets),default=0)
            w.update(costs(v))
        windows.extend(group)
        start.update(aggregate(group,metrics+costKeys))
        starts.append(start)
    d.mkdir(exist_ok=True)
    write(d,'starts',starts);write(d,'windows',windows);write(d,'targets',items)
    ids=np.random.default_rng(42104).integers(96,size=(10000,96))
    def vec(k):return np.array([v[k]for v in starts])
    def ci(x):return np.quantile(x,[.025,.975]).tolist()
    def ratio(a,b):
        x=vec(a);y=vec(b)
        return dict(less=1-x.sum()/y.sum(),ci=ci(1-x[ids].sum(1)/y[ids].sum(1)))
    def delta(x):
        z=dict(total=int(x.sum()),positive=int((x>0).sum()),mean=x.mean(),ci=ci(x[ids].mean(1)))
        if not z['positive']:z['zero95']=1-.05**(1/96)
        return z
    def timer(k,rows):
        a=np.array([w[k+'_ms']for w in rows])
        return dict(ms=a.sum(),q=np.quantile(a,[.5,.95,.99,1]).tolist(),over250=int((a>250).sum()))
    out={}
    scores=[s['pieces']for s in starts]
    out['wide']=dict(n=len(scores),failures=scores.count(241),mean=mean(scores),median=median(scores),
        best=min(scores),hits={k:sum(x<=k for x in scores)for k in (175,170,165,159,156)},zero95=1-.05**(1/96))
    out['tasks']=dict(windows=len(windows),feasible=int(vec('feasible').sum()),starts=int((vec('feasible')>0).sum()),
                      targets=len(items),roots=sum(x['roots']for x in items))
    out['savings']={k:ratio('staged_'+k,'full_'+k)for k in ('tail','nodes','checks','paths','ms')}
    out['costs']=aggregate(windows,costKeys)
    out['time']={label:{k:timer(k,r)for k in ['full','staged']} for label,r in
                 [('all',windows),('feasible',[w for w in windows if w['targets']]),('infeasible',[w for w in windows if not w['targets']])]}
    out['windows']=aggregate(windows,metrics)
    out['targets']=aggregate(items,metrics)
    out['gaps']={k:delta(vec('full')-vec(k))for k in metrics if k!='full'}
    out['fixedGaps']={k:sum(t[k]<t['full']for t in items)for k in metrics if k!='full'}
    out['windowGaps']={k:sum(t[k]<t['full']for t in windows)for k in metrics if k!='full'}
    print(json.dumps(out,indent=2))

if __name__=='__main__':analyze(Path(sys.argv[1]))
