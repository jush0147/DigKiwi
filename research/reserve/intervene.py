"""Force each proposal once and compare under held-out conditional streams."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from hashlib import sha256,shake_256
import json
from pathlib import Path
import struct
from zipfile import ZipFile

import numpy as np
from draw import HERE,N,name
from check import base
from scout.collect import rpc,store,lines
from offer import slots,nominate,evaluate
from model import encode,predict


def packet(i,t,turns,actions,manifest):
    key=bytes.fromhex(manifest['diagnostic_key'])
    p,q,h,k=struct.unpack('<4Q',shake_256(f'reserve-v1/{i}/{t}/'.encode()+key).digest(32))
    return dict(seed=manifest['seeds'][i],prefix=[x['decision']['inputs'] for x in turns[:t]],
                observed=turns[t]['observation'],actions=actions,
                worlds=[[v,u] for v in (p,q) for u in (h,k)])


def digest(x):
    return sha256(json.dumps(x,sort_keys=True).encode()).hexdigest()


def data(folder):
    manifest=json.loads((folder/'draw.json').read_bytes())
    with ZipFile(folder/'games.zip') as z:
        for i,seed in enumerate(manifest['seeds']):
            turns,end,_=base.pack.split(z.read(name(i,'wide')),seed,'wide')
            yield i,turns,manifest


def collect(folder,probe,host,cache):
    cases=list(data(folder))
    cache.mkdir(exist_ok=True,parents=True)
    def shard(j):
        items=[]
        with rpc([probe]) as propose,rpc([host]) as simulate:
            for i,g,manifest in cases[j::4]:
                f=cache/f'{digest(manifest)}-{i}.json'
                if f.exists():
                    items.append(json.loads(f.read_bytes()))
                    continue
                case=dict(i=i,t=None,probes=[])
                for t in slots():
                    if len(g)<=t+20:
                        continue
                    o=g[t]['observation']
                    wide=g[t]['decision']
                    offer=propose(o)
                    play,log,vote=offer
                    case['probes'].append([t,offer])
                    actions=nominate(log,vote,wide['inputs'])
                    if not actions:
                        assert play==wide
                        continue
                    assert play['inputs']==actions[int(vote[0]==2)]
                    job=packet(i,t,g,actions,manifest)
                    case.update(t=t,sha256=digest(job),history=simulate(job))
                    break
                tmp=f.with_suffix('.tmp')
                tmp.write_text(json.dumps(case))
                tmp.replace(f)
                items.append(case)
                print(i,case['t'],flush=True)
        return items
    with ThreadPoolExecutor(4) as pool:
        records=sorted((r for group in pool.map(shard,range(4)) for r in group),key=lambda r:r['i'])
    assert len(records)==N
    store(folder/'pairs.jsonl.gz',records)


def verify(folder,binary):
    records=lines(folder/'pairs.jsonl.gz')
    inputs=[]
    index=[]
    with rpc(['node',HERE.parent/'prism/grid.mjs']) as check:
        for (i,g,m),case in zip(data(folder),records,strict=True):
            assert case['i']==i
            for t in slots():
                if len(g)>t+20 and g[t]['observation']['hold']:
                    inputs.append((g[t]['observation'],g[t]['decision']['inputs']))
                    index.append((i,t,0))
            allowed=[t for t in slots() if len(g)>t+20]
            assert [t for t,_ in case['probes']]==[t for t in allowed if case['t'] is None or t<=case['t']]
            for t,(play,log,vote) in case['probes']:
                wide=g[t]['decision']
                actions=nominate(log,vote,wide['inputs'])
                assert (actions is not None)==(case['t']==t)
                if actions is None:
                    assert play==wide
                    continue
                assert play['inputs']==actions[int(vote[0]==2)]
                rank,gap,shared,alt=next(r for r in log if r[0]==vote[1])
                assert alt==actions[1] and gap<=220 and 0<=shared<600
                job=packet(i,t,g,actions,m)
                assert digest(job)==case['sha256'] and len(case['history'])==4
                assert check(dict(root=job['observed'],actions=actions,grid=case['history']))==160
                inputs.append((job['observed'],actions[1]))
                index.append((i,t,1))
    file=folder/'features.jsonl.gz'
    if binary:
        store(file,[[idx,*pair] for idx,pair in zip(index,encode(binary,inputs),strict=True)])
    features={}
    for idx,(id2,dig,x) in zip(index,lines(file),strict=True):
        assert idx==tuple(id2)
        if x is not None:
            assert dig in (0,1) and len(x)==202
            features[idx]=dig,x
    return records,features


def utility(x):
    return x+2*(x>=12)+4*(x>=13)


def interval(x,boot):
    return dict(mean=float(x.mean()),ci95=np.quantile(x[boot].mean(1),[.025,.975]).tolist())


def analyze(folder,binary):
    from sklearn.metrics import roc_auc_score
    records,feats=verify(folder,binary)
    params=dict(np.load(HERE/'development/after.npz',allow_pickle=False))
    forecast,paired,worlds=[],[],[]
    for (i,g,m),case in zip(data(folder),records,strict=True):
        for t in slots():
            if (i,t,0) not in feats:
                continue
            dig,x=feats[i,t,0]
            assert dig==g[t]['observation']['remaining']-g[t+1]['observation']['remaining']
            a,b,c=predict(params,np.array([x]),np.array([dig]))[0]
            d=g[t]['observation']['remaining']-g[t+20]['observation']['remaining']
            forecast.append(dict(i=i,t=t,D=d,expected=a,reach12=b,reach13=c))
        t=case['t']
        if t is None or (i,t,1) not in feats or (i,t,0) not in feats:
            continue
        first,x=zip(feats[i,t,0],feats[i,t,1])
        pred=evaluate(params,x,first)
        vote=case['probes'][-1][1][2]
        gains=[]
        for j,(a,b) in enumerate(case['history']):
            assert (a[0][1],b[0][1])==first
            assert len(a)==len(b)==20
            merge=next((k+1 for k,(u,v) in enumerate(zip(a,b)) if u[0]==v[0]),0)
            if merge:
                assert a[merge-1:]==b[merge-1:]
            aa,bb=a[-1][1],b[-1][1]
            dg=bb-aa
            du=utility(bb)-utility(aa)
            gains.append((dg,du))
            worlds.append(dict(i=i,t=t,piece=j//2,hole=j%2,wide=aa,challenger=bb,merge=merge,
                               digs=dg,utility=du))
        dd,uu=np.array(gains).T
        v=np.array(pred['values'])
        paired.append(dict(i=i,t=t,rank=vote[1],gap=vote[2],prism=int(vote[0]==2),always=1,
               immediate=int(first[1]>first[0]),positive=int(pred['gain']>0),net=int(pred['accept']),
               predicted=pred['gain'],pred_digs=v[1,0]-v[0,0],digs=dd.mean(),utility=uu.mean(),
               flip=int(dd.min()<0<dd.max()),allflat=int(np.all(dd==0)),
               prism_score=vote[5]/(vote[3]*1000)))
    for key,rows in [('forecasts',forecast),('actions',paired),('worlds',worlds)]:
        base.report.save_csv(folder/(key+'.csv'),rows)
    y,mu,p12,p13=[np.array([r[k] for r in forecast]) for k in ('D','expected','reach12','reach13')]
    summary=dict(openings=N,offers=sum(r['t'] is not None for r in records),encoded=len(paired),
                 transitions=len(worlds)*40,forecast=dict(n=len(y),mean=float(y.mean()),
                 constant=float(y.var()),mse=float(((y-mu)**2).mean()),auc12=roc_auc_score(y>=12,p12),
                 auc13=roc_auc_score(y>=13,p13)),flip=sum(r['flip'] for r in paired),
                 allflat=sum(r['allflat'] for r in paired))
    def group(k):
        return np.array([r[k] for r in paired])
    def pad(x):
        a=np.zeros(N)
        a[group('i')]=x
        return a
    rng=np.random.default_rng(678)
    boot=rng.integers(N,size=(10000,N))
    ci=rng.integers(len(paired),size=(10000,len(paired)))
    summary['differences']={}
    for key,prediction in [('digs','pred_digs'),('utility','predicted')]:
        est,actual=group(prediction),group(key)
        summary['differences'][key]=dict(prediction=interval(est,ci),observed=interval(actual,ci),
            mse=interval((actual-est)**2,ci),zero=interval(actual**2,ci),
            mse_minus_zero=interval(est**2-2*est*actual,ci),
            correlation=float(np.corrcoef(est,actual)[0,1]))
    summary['rules']={}
    for rule in ('net','positive','immediate','prism','always'):
        active=group(rule)
        delta=group('utility')*active
        summary['rules'][rule]=dict(selected=int(active.sum()),better=int((delta>0).sum()),
            worse=int((delta<0).sum()),predicted=interval(pad(active*group('predicted')),boot),
            digs=interval(pad(active*group('digs')),boot),utility=interval(pad(delta),boot))
    (folder/'intervention.json').write_text(json.dumps(summary,indent=2,allow_nan=False)+'\n')
    print(summary)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    for k in ('probe','host','cache','features'):
        p.add_argument('--'+k,type=Path)
    a=p.parse_args()
    if a.host:
        collect(a.folder,a.probe,a.host,a.cache)
    analyze(a.folder,a.features)
