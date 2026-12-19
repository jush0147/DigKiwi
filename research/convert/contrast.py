"""Per-opening and paired-action diagnostics. Never pool synthetic and actual hits."""
import argparse
import csv
import gzip
import hashlib
import json
from pathlib import Path
import struct
from zipfile import ZipFile

import numpy as np
from scipy.stats import binomtest

from collect import calls,read,pack
from probe import save


def compare(a,b,groups):
    a,b=map(np.asarray,(a,b))
    assert a.shape==b.shape
    _,idx=np.unique(groups,return_inverse=True)
    n=int(idx.max())+1
    counts=np.bincount(idx)
    boot=np.random.default_rng(4157).integers(n,size=(10000,n))
    def interval(z):
        sums=np.bincount(idx,weights=z)
        return np.quantile(sums[boot].sum(1)/counts[boot].sum(1),[.025,.975]).tolist()
    summary=dict(pairs=len(a),openings=n,base=float(a.mean()),challenger=float(b.mean()),
                 mean_delta=float((b-a).mean()),ci95=interval(b-a))
    for k in [11,12,13]:
        delta=(b>=k).astype(int)-(a>=k).astype(int)
        gained,lost=int(sum(delta>0)),int(sum(delta<0))
        summary[k]=dict(kept=int(sum((a>=k)&(b>=k))),gained=gained,lost=lost,
                        delta=float(delta.mean()),ci95=interval(delta))
        if n==len(a):
            summary[k]['p']=float(binomtest(gained,gained+lost).pvalue) if gained+lost else 1.
    return summary


def save_stats(path,stats):
    path.write_text(json.dumps(stats,indent=2,allow_nan=False)+'\n')


def development(folder):
    jobs=read(folder/'jobs.jsonl.gz')
    x=np.array(read(folder/'signals.jsonl.gz'))
    groups=np.array([j['i'] for j in jobs])
    assert (x[:,0]>0).all()
    long=np.minimum(x[:,6],x[:,7])
    policy=(long>1000)&(x[:,2]+2*x[:,3]>=-50000)
    assert np.array_equal(x[:,0]==2,policy)
    choices={'all':np.ones(len(x),dtype=bool),'mean':x[:,1]>0,'short':x[:,2]+2*x[:,3]>0,
             'long':long>0,'convert':policy}
    report={}
    rows=[dict(i=j['i'],t=j['t'],convert=int(m),mean=q[1],p12=q[2],p13=q[3],flux_score=q[4],
               long_mean=q[5],long_wide=q[6],long_flux=q[7]) for j,m,q in zip(jobs,policy,x,strict=True)]
    for arm in ('wide','flux'):
        paths=read(folder/(arm+'.jsonl.gz'))
        for [pair] in paths:
            assert all(not dead and len(gain)==20 and gain==sorted(gain) for gain,dead in pair)
        a,b=np.array([[p[-1] for p,_ in pair] for [pair] in paths]).T
        for r,u,v in zip(rows,a,b,strict=True):
            r[arm+'_wide_first']=u
            r[arm+'_flux_first']=v
        report[arm]={k:compare(a[m],b[m],groups[m]) for k,m in choices.items()}
    for k in (12,13):
        discordance=np.array([[int(r[arm+'_flux_first']>=k)-int(r[arm+'_wide_first']>=k)
                               for arm in ('wide','flux')] for r in rows])
        a,b=discordance.T
        report[f'joint{k}']=dict(one_only=int(np.sum((a!=0)^(b!=0))),
                                 agree=int(np.sum(a*b>0)),opposite=int(np.sum(a*b<0)),
                                 neither=int(np.sum((a==0)&(b==0))))
    save(rows,folder/'pairs.csv')
    save_stats(folder/'contrast.json',report)


def selected(folder):
    with (folder/'routes.csv').open() as f:
        rows=[r for r in csv.DictReader(f) if r['live']=='1']
    jobs=[]
    with ZipFile(folder/'games.zip') as z:
        for r in rows:
            i,t=int(r['i']),int(r['first_locked'])
            assert 12<=t<120
            a,b=[list(map(json.loads,gzip.decompress(z.read(f'{i:03}-{arm}.jsonl.gz')).splitlines()))
                 for arm in ['wide','convert']]
            assert a[-1]['seed']==b[-1]['seed']
            o=a[t]['observation']
            assert o==b[t]['observation'] and o['hold'] is not None
            prefix=[v['decision']['inputs'] for v in a[:t]]
            assert prefix==[v['decision']['inputs'] for v in b[:t]]
            actions=[v[t]['decision']['inputs'] for v in [a,b]]
            assert actions[0]!=actions[1]
            key=json.dumps(o,sort_keys=True,separators=(',',':')).encode()
            stream=hashlib.shake_256(b'DigKiwi/Convert/follow/v1\0'+key).digest(3*16)
            jobs.append(dict(seed=a[-1]['seed'],prefix=prefix,observed=o,actions=actions,
                             worlds=list(struct.iter_unpack('<QQ',stream))))
            for name,game in [('wide',a),('convert',b)]:
                rem=game[t+20]['observation']['remaining'] if t+20<len(game)-1 else 100-game[-1]['cleared']
                r[name]=o['remaining']-rem
    return rows,jobs


def follow(folder,host):
    rows,jobs=selected(folder)
    if not jobs:
        save_stats(folder/'effect.json',dict(selected=0))
        return
    path=folder/'follow.jsonl.gz'
    if host:
        pack(path,calls(host,jobs,'wide'))
    samples=read(path)
    trials=[]
    for r,group in zip(rows,samples,strict=True):
        assert len(group)==3
        for j,pair in enumerate(group):
            assert len(pair)==2
            assert all(len(p)==20 and not dead and p==sorted(p) for p,dead in pair)
            trials.append(dict(i=r['i'],world=j,wide=pair[0][0][-1],convert=pair[1][0][-1]))
    def comp(data):
        return compare(*[[r[k] for r in data] for k in ('wide','convert','i')])
    save(rows,folder/'selected.csv')
    save_stats(folder/'effect.json',dict(selected=len(rows),actual=comp(rows),synthetic=comp(trials)))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode',choices=['development','follow'])
    p.add_argument('folder',type=Path)
    p.add_argument('--host',type=Path)
    args=p.parse_args()
    if args.mode=='development':
        development(args.folder)
    else:
        follow(args.folder,args.host)
