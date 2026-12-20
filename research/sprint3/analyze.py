"""Complete triples, same-stream verification, phase trajectories and paired tails."""
import argparse
from collections import Counter
import gzip
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from scipy.stats import binomtest

from draw import ARMS,N,name
from check import base
from sub160.score import game,progress,sessions

POINTS=(8,24,56,80,104,112,140,159)
PAIRS=[('sprint','wide_v2'),('sprint','flux'),('wide_v2','flux')]
BINARY=('hit','le165','le167','le170','le175','ge90','ge94')
FRACTION=N//10
NUMERIC=('penalty','bound159','cpu_s',*[f'D{t}' for t in POINTS],'early','middle','late','closing')


def read(path):
    return json.loads(path.read_bytes())


def save(path,value):
    path.write_text(json.dumps(value,indent=2,allow_nan=False)+'\n')


def streams(moves):
    pieces,holes=[],[]
    for t,turn in enumerate(moves):
        o=turn['observation']
        assert len(o['next'])==5
        offset=t+int(o['hold'] is not None)
        for j,p in enumerate([o['current'],*o['next']],offset):
            if j==len(pieces):
                pieces.append(p)
            assert pieces[j]==p
        g=o['garbage_rows']
        for j,r in enumerate(reversed(o['rows'][:g]),100-o['remaining']):
            if j==len(holes):
                holes.append(r)
            assert holes[j]==r
    return pieces,holes


def link(games):
    observed=[streams(games[a]) for a in ARMS]
    lengths=[]
    for sequences in zip(*observed):
        n=min(map(len,sequences))
        assert all(x[:n]==sequences[0][:n] for x in sequences)
        for a,b in PAIRS:
            u,v=[sequences[ARMS.index(k)] for k in (a,b)]
            size=min(len(u),len(v))
            assert u[:size]==v[:size]
        lengths.append(n)
    return lengths


def shape(x,k):
    x=np.sort(np.asarray(x),axis=-1)
    mean=x.mean(axis=-1)
    lo=x[...,:k].mean(axis=-1)
    hi=x[...,-k:].mean(axis=-1)
    return dict(best12=lo,best12_minus_mean=lo-mean,worst12=hi,
                worst12_minus_mean=hi-mean,sd=x.std(axis=-1,ddof=1))


def tails(x,y):
    # x and y share opening indices. Rank separately *within* every resample.
    idx=np.random.default_rng(8163).integers(N,size=(10000,N))
    a,b=shape(x,FRACTION),shape(y,FRACTION)
    u,v=shape(x[idx],FRACTION),shape(y[idx],FRACTION)
    return {k:dict(delta=float(a[k]-b[k]),ci95=np.quantile(u[k]-v[k],[.025,.975]).tolist())
            for k in u}


def hit(x,y):
    return dict(base.paired_hit(x,y),ci95=base.delta(np.asarray(x,int),np.asarray(y,int))['ci95'])


def compare(folder):
    manifest=read(folder/'draw.json')
    assert len(set(manifest['seeds']))==base.N==N
    assert read(folder/'physics.json')['games_sha256']==sha256((folder/'games.zip').read_bytes()).hexdigest()
    checks=read(folder/'extended.json')['counts']
    assert checks['ignored_inputs']==checks['mismatches']==0
    cpu=read(folder/'cpu.json')
    data={a:[] for a in ARMS}
    paths={a:[] for a in ARMS}
    times={a:[] for a in ARMS}
    before={a:[] for a in ARMS}
    records,changes,source=[],[],[]
    with ZipFile(folder/'games.zip') as z:
        for i,seed in enumerate(manifest['seeds']):
            games={}
            for a in ARMS:
                f=name(i,a)
                moves,end,_=base.pack.split(z.read(f),seed,a)
                notes=json.loads(gzip.decompress(z.read('path-'+f)))
                assert len(notes)==len(moves)
                games[a]=moves
                r,session=game(i,a,moves,end,notes,cpu[f])
                d=progress(moves,end)
                r.update({f'D{t}':int(d[t]) for t in POINTS})
                r.update(le167=int(end['status']=='finish' and end['pieces']<=167),
                         early=int(d[56]),middle=int(d[104]-d[56]),late=int(d[159]-d[104]),
                         closing=int(d[159]-d[112]),keys=sum(len(t['decision']['inputs']) for t in moves))
                records.append(r)
                data[a].append(r)
                paths[a].append(session)
                times[a].extend(t['wall_us']/1000 for t in moves)
                before[a].extend(t['wall_us']/1000 for t in moves[:r['bound159']])
            p,h=link(games)
            source.append(dict(i=i,seed=seed,shared_draws=p,shared_holes=h))
            for a,b in PAIRS:
                x,y=games[a],games[b]
                t=base.first(x,y)
                equal=[j for j,(u,v) in enumerate(zip(x,y)) if t is not None and j>t and
                       u['observation']==v['observation']]
                changes.append(dict(i=i,a=a,b=b,locked=t,first_reunion=min(equal,default=None),
                                    same104=x[104]['observation']==y[104]['observation']
                                    if min(len(x),len(y))>104 else False))
    base.report.save_csv(folder/'paired.csv',records)
    base.report.save_csv(folder/'streams.csv',source)
    base.report.save_csv(folder/'routes.csv',changes)
    results,windows,detail={},{},[]
    def vals(a,k):
        return np.array([r[k] for r in data[a]])
    for a in ARMS:
        p=vals(a,'penalty')
        finished=p[p<241]
        hits=int(vals(a,'hit').sum())
        results[a]=dict(n=N,hits=hits,upper95=base.upper(N,hits),finishes=len(finished),
            best=int(finished.min()) if len(finished) else None,
            mean=float(finished.mean()) if len(finished) else None,median=float(np.median(p)),
            quantiles=np.quantile(p,[.05,.1,.25,.5,.75,.9,.95]).tolist(),
            sums={k:int(vals(a,k).sum()) for k in BINARY},means={k:float(vals(a,k).mean()) for k in NUMERIC},
            shape={k:{key:float(v) for key,v in shape(vals(a,k),FRACTION).items()}
                   for k in ('penalty','D104','D159')},
            max159=int(vals(a,'D159').max()),last_bound=int(vals(a,'bound159').max()),
            over250=int(sum(t>250 for t in times[a])),
            before_bound=dict(n=len(before[a]),over250=sum(t>250 for t in before[a]),max_ms=max(before[a],default=None)),
            wall_ms=np.quantile(times[a],[.50,.95,.99,1],method='inverted_cdf').tolist(),sessions={})
        for cap,budget in [(2,100),(2,65),(3,100),(3,65)]:
            start=len(detail)
            w=f'{cap}-{budget}'
            wins=sessions(a,paths[a],cap,budget,detail)
            windows[a,w]=wins
            remaining={row['session']:row['ms_left'] for row in detail[start:]}
            assert len(remaining)==len(wins)
            results[a]['sessions'][w]=dict(n=len(wins),starts=len(detail)-start,hits=sum(wins),
                                          mean_elapsed_s=180-float(np.mean(list(remaining.values())))/1000,
                                          upper95=base.upper(len(wins),sum(wins)))
    base.report.save_csv(folder/'sessions.csv',detail)
    for a,b in PAIRS:
        pair={k:base.delta(vals(a,k),vals(b,k)) for k in NUMERIC}
        pair.update({k:hit(vals(a,k),vals(b,k)) for k in BINARY})
        pair['shape']={k:tails(vals(a,k),vals(b,k)) for k in ('penalty','D104','D159')}
        pair['sessions']=hit(windows[a,'2-100'],windows[b,'2-100'])
        diffs=[r for r in changes if (r['a'],r['b'])==(a,b)]
        forks=[r['locked'] for r in diffs if r['locked'] is not None]
        pair.update(changed=len(forks),median_fork=float(np.median(forks)) if forks else None,
                    reunions=sum(r['first_reunion'] is not None for r in diffs),
                    same104=sum(r['same104'] for r in diffs))
        win,loss=pair['penalty']['low'],pair['penalty']['high']
        pair['sign_p']=float(binomtest(win,win+loss).pvalue) if win+loss else 1.
        results[a+'_minus_'+b]=pair
    results['overlap']={k:dict(Counter('+'.join(a for a in ARMS if data[a][i][k]) or 'none'
                                      for i in range(N))) for k in ['le175','le170','ge90']}
    save(folder/'summary.json',results)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    compare(**vars(p.parse_args()))
