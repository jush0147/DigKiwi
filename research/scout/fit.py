"""Train differences from matched outcomes. No policy IDs or seed features."""
import argparse
import csv
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
from scipy.optimize import nnls

if __package__:
    from .collect import HERE,RESEARCH,lines
else:
    from collect import HERE,RESEARCH,lines

# Rounded scales from the absolute deviations of the legacy proposals.
SCALE=np.array([250,50000,10000,65000,500,15000,15000,300,180],dtype=np.int64)
CUT=100000
SOURCES={'flux':1,'short':2,'runner_up':4,'all':7}


def features(v):
    x=np.array(v,dtype=np.int64)
    return np.sign(x)*np.minimum(1800,np.abs(x)*1000//SCALE)


def utility(d):
    return d+2*int(d>=12)+4*int(d>=13)


def fit(rows):
    x,y=zip(*[(features(v),utility(b)-utility(a)) for v,a,b in rows if v is not None])
    x=np.asarray(x)/1000
    prior=np.eye(x.shape[1])*(len(x)/16)**.5
    w,_=nnls(np.vstack([x,prior]),np.r_[y,np.zeros(len(prior))])
    return np.rint(w*1000).astype(np.int64)


def training(folder,branches):
    pairs=RESEARCH/'convert/development'
    with (pairs/'pairs.csv').open() as f:
        data=list(csv.DictReader(f))
    legacy=lines(folder/'legacy.jsonl.gz')
    assert len(data)==len(legacy)==479
    out=[]
    for (j,v),r in zip(legacy,data,strict=True):
        assert j==len(out)
        out.append((v,int(r['wide_wide_first']),int(r['wide_flux_first'])))
    for row in branches:
        if row['study']=='sprint3':
            continue
        for (_,_,v),res in zip(row['offers'][1:],row['results'],strict=True):
            out.append((v,row['wide'],res['digs']))
    return out


def choose(row,w,mode,mask):
    best=CUT
    pick=0
    for i,(src,_,v) in enumerate(row['offers'][1:],1):
        if not src&mask:
            continue
        if mode=='oracle':
            if row['results'][i-1]['digs']>max([row['wide']]+([row['results'][pick-1]['digs']] if pick else [])):
                pick=i
        elif mode=='first':
            return i
        elif v is not None and mode=='convert':
            if src&1 and min(v[5:7])>1000 and v[1]+2*v[2]>=-50000:
                return i
        elif v is not None:
            score=int(features(v)@w)
            if score>best:
                best=score
                pick=i
    return pick


def analyze(rows,w,mode,mask):
    # Keep boards with no offer, losses and ties.
    records=[]
    for r in rows:
        p=choose(r,w,mode,mask)
        a=r['wide']
        picks=[m['digs'] for x,m in zip(r['offers'][1:],r['results']) if x[0]&mask]
        b=r['results'][p-1]['digs'] if p else a
        records.append([a,b,int(bool(picks)),int(p>0),max([a]+picks),utility(b)-utility(a)])
    a,b,eligible,swap,ceiling,gain=np.asarray(records).T
    return dict(positions=len(a),offered=int(eligible.sum()),swaps=int(swap.sum()),
                improved=int(sum(b>a)),hurt=int(sum(b<a)),flat_swaps=int(swap[b==a].sum()),
                best_gain=int(sum(ceiling-a)),realized=int(sum(b-a)),utility_delta=int(sum(gain)),
                **{f'ge{k}':dict(before=int(sum(a>=k)),after=int(sum(b>=k)),
                    gained=int(sum((b>=k)&(a<k))),lost=int(sum((b<k)&(a>=k))),
                    available=int(sum((ceiling>=k)&(a<k)))) for k in (12,13)})


def run(folder):
    rows=lines(folder/'branches.jsonl.gz')
    pairs=training(folder,rows)
    w=fit(pairs)
    model=' '.join(map(str,[*SCALE,*w,CUT]))+'\n'
    (folder/'weights.txt').write_text(model)
    out=dict(rows=len(pairs),valid=sum(v is not None for v,a,b in pairs),scales=SCALE.tolist(),
             coef=w.tolist(),cut=CUT,weights_sha256=sha256(model.encode()).hexdigest())
    for k,hold in [('fit_positions',False),('transfer',True)]:
        group=[r for r in rows if (r['study']=='sprint3')==hold]
        results=dict(starts=len(set((r['study'],r['i']) for r in group)),
                     sources=dict(Counter(x[0] for r in group for x in r['offers'][1:])))
        for source,mask in SOURCES.items():
            results[source]=analyze(group,w,'scout',mask)
        results['convert']=analyze([r if r['t']>=12 else dict(r,offers=r['offers'][:1],results=[])
                                    for r in group],w,'convert',1)
        results['always']=analyze(group,w,'first',7)
        results['oracle']=analyze(group,w,'oracle',7)
        out[k]=results
    (folder/'fit.json').write_text(json.dumps(out,indent=2)+'\n')
    print(model,out['transfer']['all'],out['transfer']['convert'])


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    run(**vars(p.parse_args()))
