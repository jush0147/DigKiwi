"""Primary clock and progress projections for 159. Keep legacy 161 checks separate."""
import argparse
import gzip
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from draw import N,ARMS,name
from check import base
from relay.evaluate import sessions
from audit_bounded_independent import supply_ref

TARGET=159


def excluded(turn):
    o=turn['observation']
    known=[o['current'],*o['next']]
    assert len(known)==6
    return supply_ref(max(0,TARGET-o['locked']),o['hold'],known,turn['mask'])<o['remaining']


def stop(moves):
    return next((i for i,t in enumerate(moves[:TARGET]) if excluded(t)),min(TARGET,len(moves)))


def progress(moves,end):
    d=[100-t['observation']['remaining'] for t in moves[:TARGET]]
    assert len(d)==min(TARGET,end['pieces'])
    return np.array(d+[end['cleared']]*(TARGET-len(d)+1)) if end['pieces']<=TARGET else np.array(
        d+[100-moves[TARGET]['observation']['remaining']])


def game(i,arm,moves,end,notes,cpu):
    d=progress(moves,end)
    assert len(d)==TARGET+1 and d[0]==0 and np.all(np.isin(np.diff(d),[0,1]))
    ok=end['status']=='finish'
    locks=end['pieces']
    win=ok and locks<=TARGET
    proof=stop(moves)
    assert not win or proof==locks
    path=[]
    for j,(t,n) in enumerate(zip(moves[:TARGET],notes[:TARGET],strict=True)):
        err=isinstance(n,dict)
        # Import only the cost, contact guard and Bound flags read by the Relay clock.
        path.append((t['wall_us'],None,j>=proof,None,None,None,None,
                     0 if err else n[2],0 if err else n[5],err))
    # One record per opening, irrespective of how many starts fit in a session.
    lengths=np.array([14,28,42])
    offsets=np.arange(118)[:,None]
    gain=d[offsets+lengths]-d[offsets]
    crossings=gain>=np.array([9,18,27])
    row=dict(i=i,seed=end['seed'],arm=arm,status=end['status'],pieces=locks,
             penalty=locks if ok else 241,hit=int(win),D159=int(d[-1]),bound159=proof,
             ge90=int(d[-1]>=90),ge94=int(d[-1]>=94),
             le165=int(ok and locks<=165),le170=int(ok and locks<=170),le175=int(ok and locks<=175),
             pace14=int(crossings[:,0].sum()),pace28=int(crossings[:,1].sum()),
             pace42=int(crossings[:,2].sum()),joint=int(crossings.all(axis=1).sum()),cpu_s=cpu)
    return row,dict(i=i,moves=path,status='limit' if locks>TARGET else end['status'])


def score(folder):
    manifest=json.loads((folder/'draw.json').read_bytes())
    assert len(set(manifest['seeds']))==N==base.N
    assert json.loads((folder/'physics.json').read_bytes())['games_sha256']==sha256((folder/'games.zip').read_bytes()).hexdigest()
    extended=json.loads((folder/'extended.json').read_bytes())['counts']
    assert extended['ignored_inputs']==extended['mismatches']==0
    cpu=json.loads((folder/'cpu.json').read_bytes())
    data={a:[] for a in ARMS}
    paths={a:[] for a in ARMS}
    times={a:[] for a in ARMS}
    records,changes=[],[]
    with ZipFile(folder/'games.zip') as z:
        for i,seed in enumerate(manifest['seeds']):
            games=[]
            for a in ARMS:
                f=name(i,a)
                moves,end,_=base.pack.split(z.read(f),seed,a)
                notes=json.loads(gzip.decompress(z.read('path-'+f)))
                assert len(notes)==len(moves)
                r,session=game(i,a,moves,end,notes,cpu[f])
                records.append(r)
                games.append(moves)
                data[a].append(r)
                paths[a].append(session)
                times[a].extend(t['wall_us']/1000 for t in moves)
            t=base.first(*games)
            changes.append(dict(i=i,locked=t,live=int(t is not None and t<records[-2]['bound159'])))
    base.report.save_csv(folder/'paired.csv',records)
    base.report.save_csv(folder/'forks.csv',changes)
    results={}
    windows={}
    detail=[]
    def vals(a,k):
        return np.array([r[k] for r in data[a]])
    binary=['hit','ge90','ge94','le165','le170','le175']
    continuous=['penalty','D159','bound159','cpu_s','pace14','pace28','pace42','joint']
    for a in ARMS:
        p=vals(a,'penalty')
        successes=p[p<241]
        hit=int(vals(a,'hit').sum())
        results[a]=dict(n=N,hits=hit,upper95=base.upper(N,hit),finishes=len(successes),
                        best=int(successes.min()) if len(successes) else None,
                        mean=float(successes.mean()) if len(successes) else None,
                        sums={k:int(vals(a,k).sum()) for k in binary+continuous[4:]},
                        means={k:float(vals(a,k).mean()) for k in continuous},
                        max159=int(vals(a,'D159').max()),last_bound=int(vals(a,'bound159').max()),
                        over250=int(sum(t>250 for t in times[a])),
                        wall_ms=np.quantile(times[a],[.5,.95,.99,1],method='inverted_cdf').tolist(),
                        sessions={})
        for cap,budget in [(2,100),(2,65),(3,100),(3,65)]:
            start=len(detail)
            w=f'{cap}-{budget}'
            hits=sessions(a,paths[a],cap,budget,detail)
            windows[a,w]=hits
            results[a]['sessions'][w]=dict(n=len(hits),starts=len(detail)-start,hits=sum(hits),
                                          upper95=base.upper(len(hits),sum(hits)))
    base.report.save_csv(folder/'sessions.csv',detail)
    results['delta']={k:base.delta(vals('carry',k),vals('wide',k)) for k in continuous}
    results['delta'].update({k:base.paired_hit(vals('carry',k),vals('wide',k)) for k in binary})
    results['delta'].update(sessions=base.paired_hit(windows['carry','2-100'],windows['wide','2-100']),
                            changed=sum(t['locked'] is not None for t in changes),
                            live=sum(t['live'] for t in changes))
    (folder/'summary.json').write_text(json.dumps(results,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    score(**vars(p.parse_args()))
