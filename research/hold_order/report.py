"""Aggregate counts per start, retaining all zero-opportunity games."""
from pathlib import Path
from statistics import mean,median
from collections import Counter
import gzip,sys,json,csv
import numpy as np

def stream(name):
    with gzip.open('blind/'+name+'.jsonl.gz')as f:yield from map(json.loads,f)

def pool(o):
    n=o['locked']%7
    return ''.join(p for p in 'IOTSZJL' if p not in o['next'][-n:])

def games():
    seeds=json.load(open('blind/draw.json'))['seeds']
    assert len(seeds)==64
    for i,(s,tr,data)in enumerate(zip(seeds,stream('wide'),stream('measure'),strict=True)):
        end=tr.pop()
        assert end['seed']==s and end['limit']==240 and end['strategy']=='wide'
        assert end['source']=='reject' and end['bound']is None
        ok=[]
        for t,row in enumerate(tr):
            o=row['observation']
            assert o['locked']==t
            m=7-t%7
            if o['hold'] and 2<=m<=4 and o['garbage_rows']>=m+5 and t+m+7<=240 and row['decision']['action']=='play':
                ok.append(t)
        assert ok==[v['t'] for v in data]
        for v in data:
            tail=pool(tr[v['t']]['observation'])
            assert len(tail)==v['m'] and ('O'in tail)==v['O']
            v['pool']=tail
        yield i,s,tr,end,data

def missing(v,j):
    a=v['scores'][j]
    return sorted((set(a['holds'])&set(v['pool']))-set(a['common']))

def counts(data,j):
    totals=Counter()
    for v in data:
        a=v['scores'][j]
        for key in ('any','six','fast','wide','holds','fixed','common','inside','outside','shared','rootWide','x'):
            totals[key]+=int(bool(a.get(key)))
        totals['inHold']+=int(bool(set(a['holds'])&set(v['pool'])))
        totals['gap']+=int(bool(missing(v,j)))
        totals['targets']+=len(missing(v,j))
        totals['noCommon']+=int(bool(missing(v,j)) and not a['n'])
        totals['noX']+=int(bool(missing(v,j)) and not a.get('x'))
        totals['oracleOnly']+=int(a['oracle']>a['n'])
        totals['adaptive']+=int(a['n']>a['shared'])
        for key in ('n','oracle','pairs','first','shared','moves'):
            totals['sum_'+key]+=a[key]
    return dict(windows=len(data),**totals)

def write(d,k,it):
    with (d/(k+'.csv')).open('w') as f:
        w=csv.DictWriter(f,it[0].keys(),lineterminator='\n')
        w.writeheader()
        w.writerows(it)

def main(d):
    d.mkdir(exist_ok=True)
    starts=[];wins=[];rows=[]
    for i,s,tr,end,data in games():
        pieces=end['pieces'] if end['status']=='finish' else 241
        three=[r for r in data if r['m']==3]
        starts.append(dict(game=i,seed=s,score=pieces,windows=len(data),three=len(three),
                           gaps=sum(bool(missing(v,0))for v in three),
                           cleanGaps=sum(bool(missing(v,1))for v in three)))
        wins.extend(data)
        for v in data:
            r=dict(game=i,t=v['t'],pool=v['pool'],paths=v['all']['paths'],reduced=v['small']['paths'])
            for prefix,a in zip(['','next_'],v['scores']):
                for k in ('any','holds','common','n','inside','outside','six','shared','fixed','moves','first','wide','rootWide','fast','x','xHold','oracle'):
                    r[prefix+k]=a.get(k,'')
            rows.append(r)
    write(d,'starts',starts)
    write(d,'windows',rows)
    ids=np.random.default_rng(408031).integers(64,size=(10000,64))
    def ci(k):
        a=np.array([v[k]for v in starts])
        return dict(total=int(a.sum()),positive=int((a>0).sum()),mean=float(a.mean()),
                    ci=np.quantile(a[ids].mean(1),[.025,.975]).tolist())
    scores=[v['score']for v in starts]
    out=dict(n=len(scores),mean=mean(scores),median=median(scores),best=min(scores),
             failed=scores.count(241),hits={k:sum(v<=k for v in scores)for k in (175,170,165,159,156)},
             zero95=1-.05**(1/len(scores)),primary=ci('gaps'),clean=ci('cleanGaps'))
    for m in (2,3,4,'all'):
        a=[v for v in wins if m=='all'or v['m']==m]
        z=dict(basic=counts(a,0),clean=counts(a,1))
        for j,k in enumerate(('all','small')):
            t=[v['clock'][j]for v in a]
            z[k]=dict(nodes=sum(v[k]['nodes']for v in a),paths=sum(v[k]['paths']for v in a),
                      checks=sum(v[k]['checks']for v in a),ms=sum(t),quantiles=np.quantile(t,[.5,.95,.99,1]).tolist(),
                      over250=sum(v>250 for v in t))
        out[str(m)]=z
    print(json.dumps(out,indent=2))

if __name__=='__main__':main(Path(sys.argv[1]))
