"""Exploratory 42-lock follow-up to the predeclared 21-lock interventions."""
import argparse
import gzip
import json
from pathlib import Path
import subprocess
from zipfile import ZipFile

from paired import decode, digs, base
from draw import HERE, name, N


def extend(folder,binary,play):
    witness=play is not None
    jobs=[]
    rows=[]
    if witness:
        *wide,end=map(json.loads,subprocess.check_output([play,'--strategy','wide','--seed',
                                                         '13561664937333871548','--trace']).splitlines())
        assert end['pieces']==165
        forks=decode((folder/'witness-pairs.jsonl.gz').read_bytes())[0]
        for f in forks:
            jobs.append(dict(wide=[v['observation'] for v in wide],path=f['path'],horizon=161))
    else:
        with ZipFile(folder/'games.zip') as z:
            data=decode((folder/'pairs.jsonl.gz').read_bytes())
            assert len(data)==N
            for i,group in enumerate(data):
                for f in group:
                    if f['log'][0]!=2:
                        continue
                    t=f['locked']
                    assert t<=119 and len(f['path'])==21
                    wide,relay=[decode(z.read(name(i,a))) for a in ('wide','relay')]
                    jobs.append(dict(wide=[v['observation'] for v in wide[:-1]],path=f['path'],horizon=t+42))
                    rows.append(dict(i=i,t=t,wide21=digs(wide,t+21)-digs(wide,t),
                                     forced21=f['path'][0][0]['remaining']-f['path'][-1][2],
                                     wide=digs(wide,t+42)-digs(wide,t),
                                     repeated=digs(relay,t+42)-digs(relay,t)))
    path=folder/'extension.jsonl.gz'
    cmd=['node',HERE/'extend.mjs']
    if binary:
        cmd.append(binary)
    else:
        for job,record in zip(jobs,decode(path.read_bytes()),strict=True):
            job['replay']=record['turns']
    payload=''.join(json.dumps(job)+'\n' for job in jobs)
    raw=subprocess.check_output(cmd,input=payload.encode())
    if binary:
        path.write_bytes(gzip.compress(raw,mtime=0))
    results=decode(path.read_bytes())
    assert results==list(map(json.loads,raw.splitlines()))
    if witness:
        diagnostics=[]
        for fork,answer in zip(forks,results,strict=True):
            t=fork['locked']
            recorded=fork['path']
            diagnostics.append(dict(t=t,D161=100-answer['remaining'],
                reunion=next((o['locked'] for o,_,_ in recorded[1:]
                             if o==wide[o['locked']]['observation']),None)))
        (folder/'extension.json').write_text(json.dumps(diagnostics,indent=2)+'\n')
        print(diagnostics)
        return
    import numpy as np
    for row,job,r in zip(rows,jobs,results,strict=True):
        assert r['locked']==job['horizon'] and len(r['turns'])==21
        row['forced']=job['path'][0][0]['remaining']-r['remaining']
    base.report.save_csv(folder/'extension.csv',rows)
    x=np.array([r['wide'] for r in rows])
    stats={}
    for field in ['forced','repeated']:
        y=np.array([r[field] for r in rows])
        stats[field]=dict(n=len(x),digs=base.delta(y,x),ge26=base.paired_hit(y>=26,x>=26))
    for label,sign in [('tie',0),('gain',1),('loss',-1)]:
        mask=[np.sign(r['forced21']-r['wide21'])==sign for r in rows]
        y=np.array([r['forced'] for r in rows])
        if any(mask):
            stats[label+'_at_21']=dict(n=int(sum(mask)),digs=base.delta(y[mask],x[mask]))
    (folder/'extension.json').write_text(json.dumps(stats,indent=2)+'\n')
    print(stats)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('--binary',type=Path)
    p.add_argument('--play',type=Path)
    extend(**vars(p.parse_args()))
