"""Offline full traces, physics, public stops and consecutive time windows."""
import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys
from zipfile import ZipFile

import numpy as np
from draw import N, HERE, ARMS, jobs, name, validate
TOOLS=HERE.parent/'tail_value'
sys.path.append(str(TOOLS))
import pack
from tail_value.analyze import Prefix, upper
from tail_stats import paired_hit
import report

SCALE=1.1202329118645449
PAIRS=[('v2','v0'),('ledge','v2')]


def wide(blob,seed,arm):
    assert arm in ARMS
    return pack.archive.check(blob,seed,'wide')


def sessions(a,games,cap,budget,detail):
    hits=[]
    for start in range(0,N,cap):
        ms=180000
        hit=False
        for game in games[start:start+cap]:
            if ms<10000+100*1000/3.68:
                break
            ms-=10000
            n=0
            for move in game['moves']:
                if move[1] or move[2]:
                    reason='gate'
                    ms=max(ms-15,0)
                    break
                compute=(move[0]+move[8])*SCALE/1000+15
                ms-=1000/3.68+max(0,compute-budget)
                if ms<0:
                    reason='time'
                    ms=0
                    break
                if move[9] or 3+60.1*move[7]>=350:
                    reason='abort'
                    break
                n+=1
            else:
                reason=game['status']
                hit=reason=='finish'
            detail.append(dict(arm=a,cap=cap,budget=budget,session=start//cap,i=game['i'],
                               locks=n,reason=reason,ms_left=round(ms,3),hit=int(hit)))
            if reason in ('time','abort','no_move','finish'):
                break
        hits.append(hit)
    return hits


def delta(x,y):
    d=np.array(x)-np.array(y)
    n=len(d)
    rep=np.random.default_rng(3614).integers(n,size=(10000,n))
    return dict(mean=float(d.mean()),ci95=np.quantile(d[rep].mean(1),[.025,.975]).tolist(),
                low=int(sum(d<0)),equal=int(sum(d==0)),high=int(sum(d>0)))


def first(x,y):
    for j,(a,b) in enumerate(zip(x,y)):
        assert a['observation']==b['observation']
        if a['decision']['inputs']!=b['decision']['inputs']:
            return j
    assert len(x)==len(y)
    return None


def summarize(folder,info):
    report.check=wide
    digest=json.loads((folder/'physics.json').read_bytes())['games_sha256']
    assert sha256((folder/'games.zip').read_bytes()).hexdigest()==digest
    assert not json.loads((folder/'extended.json').read_bytes())['counts']['mismatches']
    cpu=json.loads((folder/'cpu.json').read_bytes())
    games={a:[] for a in ARMS}
    latencies={a:[] for a in ARMS}
    risk=report.rates()
    records,divergences,detail=[],[],[]
    with ZipFile(folder/'games.zip') as z:
        for i,seed in enumerate(info['seeds']):
            paths={}
            for a in ARMS:
                v=Prefix(z,i,a,seed)
                g=report.load(v,i,a,seed,risk)
                r=g['row']
                end=v.end
                ok=end['status']=='finish'
                p=end['pieces']
                r.update(terminal=end['status'],pieces=p,penalty=p if ok else 241,
                         ge90=int(r['digs']>=90),le170=int(ok and p<=170),le175=int(ok and p<=175),
                         cpu_s=cpu[name(i,a)])
                r['legacy_serial_s']=r.pop('seconds')
                records.append(r)
                games[a].append(g)
                paths[a]=pack.split(z.read(name(i,a)),seed,a)[0]
                latencies[a].extend(m['wall_us']/1000 for m in paths[a])
            for a,b in PAIRS:
                j=first(paths[a],paths[b])
                l,r=games[b][-1]['row'],games[a][-1]['row']
                divergences.append(dict(i=i,candidate=a,control=b,first_locked=j,
                    delta_pieces=r['penalty']-l['penalty'],delta_digs=r['digs']-l['digs']))
    report.save_csv(folder/'paired.csv',records)
    report.save_csv(folder/'differences.csv',divergences)
    results={}
    def vals(a,k):
        return np.array([g['row'][k] for g in games[a]])
    win={}
    for a in ARMS:
        p=vals(a,'penalty')
        hits=int(vals(a,'hit').sum())
        finished=p[p<241]
        times=np.array(latencies[a])
        result=dict(n=N,hits=hits,upper95=upper(N,hits),finishes=len(finished),
                    mean=float(finished.mean()) if len(finished) else None,
                    best=int(finished.min()) if len(finished) else None,
                    digs=float(vals(a,'digs').mean()),ge90=int(vals(a,'ge90').sum()),
                    le170=int(vals(a,'le170').sum()),le175=int(vals(a,'le175').sum()),
                    cpu_s=float(vals(a,'cpu_s').mean()),locks=len(times),
                    linux_ms=np.quantile(times,[.5,.95,.99,1],method='inverted_cdf').tolist(),
                    windows={})
        for cap,budget in [(2,100),(3,100),(2,65),(3,65)]:
            counts=len(detail)
            y=sessions(a,games[a],cap,budget,detail)
            w=f'{cap}-{budget}'
            win[a,w]=y
            result['windows'][w]=dict(n=len(y),hits=sum(y),starts=len(detail)-counts,
                                      upper95=upper(len(y),sum(y)))
        results[a]=result
    report.save_csv(folder/'sessions.csv',detail)
    for a,b in PAIRS:
        row={k:delta(vals(a,k),vals(b,k)) for k in ('penalty','digs','cpu_s')}
        row.update({k:paired_hit(vals(a,k),vals(b,k)) for k in ('hit','ge90','le170','le175')})
        row.update(sessions=paired_hit(win[a,'2-100'],win[b,'2-100']),
                   changed=sum(r['candidate']==a and r['first_locked'] is not None for r in divergences),
                   cpu_ratio=results[a]['cpu_s']/results[b]['cpu_s'])
        results[f'{a}_minus_{b}']=row
    (folder/'summary.json').write_text(json.dumps(results,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    assert __debug__
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=['archive','extended','report'])
    p.add_argument('folder',type=Path)
    p.add_argument('--raw',type=Path)
    p.add_argument('--follow',action='store_true')
    args=p.parse_args()
    info=json.loads((args.folder/'draw.json').read_bytes())
    if args.command=='archive':
        validate(info['seeds'])
        pack.audit(args.folder,raw=args.raw,follow=args.follow)
        if args.raw:
            cpu={name(i,a):float((args.raw/name(i,a)).with_suffix('.cpu').read_text()) for i,a in jobs()}
            (args.folder/'cpu.json').write_text(json.dumps(cpu,indent=2)+'\n')
    elif args.command=='extended':
        sys.argv=[sys.argv[0],str(args.folder)]
        runpy.run_path(str(TOOLS/'extended.py'),run_name='__main__')
    else:
        summarize(args.folder,info)
