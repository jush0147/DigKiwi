"""Fixed-action repeatability across Scout's three historical futures."""
import argparse
import csv
import json
from pathlib import Path

import numpy as np
from paired import OLD


def indexed(path):
    with path.open() as f:
        return {tuple(int(r[k]) for k in ('i','t','offer')):r for r in csv.DictReader(f)}


def weights(ids):
    # Resample openings, retaining all positions and contrasts from an opening.
    labels,key=np.unique(ids,return_inverse=True)
    n=len(labels)
    u=np.random.default_rng(15917).multinomial(n,[1/n]*n,size=10000)[:,key]
    return np.vstack((np.ones(len(key)),u)).astype(float)


def interval(v):
    return dict(value=float(v[0]),ci95=np.quantile(v[1:],[.025,.975]).tolist())


def ratio(x,y):
    return np.divide(x,y,out=np.zeros_like(x,dtype=float),where=y!=0)


def moments(w,x,a=None,b=None):
    # Plug-in covariance of independent replicates for the same offer.
    # Negative finite-sample estimates are kept.
    z=x.astype(float)
    avg=z.mean(axis=1)
    mu=w@avg
    noise=w@z.var(axis=1,ddof=1)
    signal=w@(avg**2)-mu**2-noise/z.shape[1]
    values=dict(mean=mu,within=noise,between=signal,repeatability=ratio(signal,signal+noise))
    if a is not None:
        unpaired=w@(a.var(axis=1,ddof=1)+b.var(axis=1,ddof=1))
        values.update(independent_noise=unpaired,paired_reduction=1-ratio(noise,unpaired))
    return {k:interval(v) for k,v in values.items()}


def evaluate(folder):
    prior=indexed(OLD/'repeatability.csv')
    merge=indexed(folder/'reunion.csv')
    prefix=indexed(folder/'prefix.csv')
    assert prior.keys()==merge.keys()==prefix.keys() and len(prior)==175
    def series(d,cols):
        return np.array([[int(d[key][col]) for col in cols] for key in prior])
    a=series(prior,['wide','base1','base2'])
    b=series(prior,['alternative','alt1','alt2'])
    r=series(merge,['r0','r1','r2'])
    ids=[k[0] for k in prior]
    w=weights(ids)
    d=b-a
    assert np.all(d[r>0]==0)
    z=w/w.sum(axis=1,keepdims=True)
    stats=dict(digs=moments(z,d,a,b),abs_digs=moments(z,abs(d)),merger=moments(z,r>0),
               wide=moments(z,a),challenger=moments(z,b))
    for k in (12,13):
        x,y=(a>=k).astype(int),(b>=k).astype(int)
        stats['ge'+str(k)]=moments(z,y-x,x,y)
    groups={g:np.array([prefix[k]['group']==g for k in prior]) for g in ('high','low','missing')}
    groups.update(all=np.ones(len(d),bool),first=series(prior,['first'])[:,0]==1,
                  original_merge=r[:,0]>0,original_separate=r[:,0]==0,
                  original_win=d[:,0]>0,original_loss=d[:,0]<0)
    for flag in ['0','1']:
        groups['tie'+flag]=np.array([prefix[k]['tie']==flag for k in prior])
    runner=series(prefix,['rank'])[:,0]==1
    for g in ('high','low'):
        groups[g+'_runner']=groups[g]&runner
        groups[g+'_nonzero']=groups[g]&groups['tie0']
        groups[g+'_runner_nonzero']=groups[g]&runner&groups['tie0']
    summary={}
    def rate(mask,x):
        return ratio(w@(mask*x.mean(axis=1)),w@mask)
    for name,mask in groups.items():
        x,y,t=a[mask,1:],b[mask,1:],r[mask,1:]
        summary[name]=dict(offers=int(mask.sum()),original_mergers=int((r[mask,0]>0).sum()),
          worlds=x.size,merged=int((t>0).sum()),merge_rate=interval(rate(mask,r[:,1:]>0)),
          won=int((y>x).sum()),lost=int((y<x).sum()),flat=int((y==x).sum()),
          abs_digs=interval(rate(mask,abs(d[:,1:]))),digs=interval(rate(mask,d[:,1:])),
          ge12_added=int(((x<12)&(y>=12)).sum()),ge12_lost=int(((x>=12)&(y<12)).sum()))
    for variable,x in [('merger',r[:,1:]>0),('abs_digs',abs(d[:,1:])),('digs',d[:,1:])]:
        summary['high_minus_low_'+variable]=interval(rate(groups['high'],x)-rate(groups['low'],x))
    results=dict(positions=len({k[:2] for k in prior}),openings=len(set(ids)),by_reveals=summary,
       by_lock={k:((r>0)&(r<=k)).sum(axis=0).tolist() for k in (3,5,7,10,20)},
       merge_multiplicity=np.bincount((r>0).sum(axis=1),minlength=4).tolist(),moments=stats)
    (folder/'noise.json').write_text(json.dumps(results,indent=2,allow_nan=False)+'\n')
    print('mergers',results['merge_multiplicity'],results['by_lock'])
    for key,m in stats.items():
        print(key,{k:round(v['value'],4) for k,v in m.items()},np.round(m['repeatability']['ci95'],3))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    evaluate(**vars(p.parse_args()))
