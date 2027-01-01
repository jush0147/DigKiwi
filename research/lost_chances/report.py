"""Registered paired analysis. One resampling unit is a complete start."""
import csv,json,gzip,sys
from pathlib import Path
from statistics import mean,median
from math import factorial
from collections import Counter
import numpy as np
def stream(name):
    with gzip.open('blind/'+name+'.jsonl.gz') as f:yield from map(json.loads,f)
def games():
    seeds=json.load(open('blind/draw.json'))['seeds']
    assert len(set(seeds))==len(seeds)==96
    for i,(s,tr,obj)in enumerate(zip(seeds,stream('wide'),stream('measure'),strict=True)):
        end=tr.pop()
        assert end['seed']==s and end['strategy']=='wide'and end['source']=='reject'
        assert end['bound']is None and end['limit']==240
        expected=[]
        for t,a in enumerate(tr):
            o=a['observation']
            m=7-t%7
            assert o['locked']==t
            if o['hold'] and 2<=m<=4 and o['garbage_rows']>=m+5 and t+7+m<=240 and a['decision']['action']=='play':
                expected.append(t)
        assert expected==[v['t']for v in obj['windows']]
        jobs={str(b['T'])+'/'+str(b['target']):b for b in obj['jobs']}
        assert set(jobs)=={v['job']for v in obj['windows']}
        for v in obj['windows']:
            m=v['m'];o=tr[v['t']]['observation']
            assert v['pool']==''.join(p for p in 'IOTSZJL'if p not in o['next'][-(7-m):])
            if v.get('missing'):continue
            assert v['v']<=v['o']==sum(z.bit_count()for z in v['support'])
            assert v['v']*(24//factorial(m))+v['luck']-v['loss']==168*v['hit']
            j=jobs[v['job']]
            assert v['t']in j['times']and (j['at']is not None)==bool(v['late'])
        yield i,s,tr,end,obj

def write(d,k,rows):
    with (d/(k+'.csv')).open('w')as f:
        w=csv.DictWriter(f,rows[0].keys(),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

fields='windows available individually causal hits possible kills lateTicks regretTicks luckTicks removedTicks pricedMoves hiddenMoves earlyKills optimalKills harmNoKill earlier same later none priced hidden misrank'.split()
def row(i,v):
    seq=v['sequence']
    k,r=v['kill'],v['firstRegret']
    scale=24//factorial(v['m'])
    priced=sum(1 for s in seq if not s['loss']and s['deleted'])
    hidden=sum(1 for s in seq if s['loss']and not s['deleted'])
    x=dict(i=i,t=v['t'],m=v['m'],job=v['job'],ms=v['ms'],kill=k,first=r,
      windows=1,available=int(v['v']>0),individually=v['o']*scale,causal=v['v']*scale,
      hits=int(v['hit']),possible=int(v['possible']),kills=int(bool(k)),
      lateTicks=v['late'],regretTicks=v['loss'],luckTicks=v['luck'],
      removedTicks=v['late']+sum(s['deleted']for s in seq),
      pricedMoves=priced,hiddenMoves=hidden,earlyKills=int(bool(k and not v['late'])),
      optimalKills=int(bool(k and not v['late']and not seq[k-1]['loss'])),
      harmNoKill=int(bool(r and not k)),earlier=int(bool(k and r and r<k)),
      same=int(bool(k and r==k)),later=int(bool(k and r and r>k)),
      none=int(bool(k and not r)))
    for kind in ['hidden','misrank','priced']:x[kind]=int(kind in v['examples'])
    return x
def total(rows):
    return {k:sum(v[k]for v in rows)for k in fields}
ids=np.random.default_rng(42806).integers(96,size=(10000,96))
def ci(x):return np.quantile(x,[.025,.975]).tolist()
def summary(rows):
    a=total(rows)
    grouped=[total([v for v in rows if v['i']==i])for i in range(96)]
    def vec(k):return np.array([v[k]for v in grouped])
    den=vec('regretTicks')[ids].sum(1)
    num=vec('lateTicks')[ids].sum(1)
    good=den>0
    a['fraction']=a['lateTicks']/a['regretTicks'] if a['regretTicks'] else None
    a['ci']=ci(num[good]/den[good]) if good.any()else None
    a['excluded']=int((~good).sum())
    a['positiveStarts']={k:int((vec(k)>0).sum())for k in fields if k!='luckTicks'}
    a['regretPerStart']=a['regretTicks']/168/96
    a['regretCI']=ci(den/168/96)
    return a
def times(a):
    return dict(n=len(a),sum=sum(a),q=np.quantile(a,[.5,.95,.99,1]).tolist(),over250=sum(t>250 for t in a))

def analyze(d):
    starts=[];windows=[];jobs=[];checks=[];timesRoot=[];rows=[];missing=0
    for i,s,tr,end,obj in games():
        items=[]
        for v in obj['windows']:
            timesRoot.append(v['ms'])
            if v.get('missing'):
                missing+=1
                continue
            items.append(row(i,v))
            for j,step in enumerate(v['sequence'],1):
                rows.append(dict(i=i,t=v['t'],m=v['m'],j=j,**step))
        windows.extend(items)
        veto=set()
        for job in obj['jobs']:
            b=job['calls']
            alive=not b or b[0]['status']!='dead'
            assert not b or not alive or all(x['status']!='dead'for x in b)
            info=dict(i=i,T=job['T'],target=job['target'],sources=len(job['times']),
                      viable=int(alive),calls=len(b),at=job['at'])
            jobs.append(info)
            if job['at']:veto.add(job['at'])
            for c in b:
                checks.append(dict(i=i,T=job['T'],target=job['target'],**{k:c[k]for k in
                   ['t','D','L','status','relaxed','ms','geomMs']},**c['stats']))
        starts.append(dict(i=i,seed=s,score=end['pieces']if end['status']=='finish'else 241,
             unique=len(obj['jobs']),vetoMoves=len(veto),**total(items)))
    d.mkdir(exist_ok=True)
    for k,v in [('starts',starts),('windows',windows),('jobs',jobs),('calls',checks),('steps',rows)]:write(d,k,v)
    a=[v['score']for v in starts]
    out=dict(n=len(a),mean=mean(a),median=median(a),best=min(a),failures=a.count(241),
        hits={k:sum(v<=k for v in a)for k in [175,170,165,159,156]},zero95=1-.05**(1/96),
        missing=missing,all=summary(windows))
    for m in (2,3,4):out[str(m)]=summary([v for v in windows if v['m']==m])
    out['jobs']=dict(n=len(jobs),viable=sum(j['viable']for j in jobs),
        vetoes=sum(bool(j['at'])for j in jobs),distinct=sum(v['vetoMoves']for v in starts),
        positive=sum(v['vetoMoves']>0 for v in starts),
        decisions=Counter(c['status']+'/'+c['relaxed']for c in checks),
        byRemaining=Counter(c['L']for c in checks if c['status']=='veto'))
    out['timing']=dict(root=times(timesRoot),exact=times([c['ms']for c in checks]),
        relaxed=times([c['geomMs']for c in checks]),veto=times([c['ms']for c in checks if c['status']=='veto']))
    print(json.dumps(out,indent=2))
if __name__=='__main__':analyze(Path(sys.argv[1]))
