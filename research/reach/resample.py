"""Exploratory replay of every changed action on shared synthetic futures."""
import argparse
import csv
import gzip
import hashlib
import json
from pathlib import Path
import struct

import numpy as np

from probe import calls, save


def worlds(obs):
    key = json.dumps(obs, sort_keys=True, separators=(',', ':')).encode()
    payload = hashlib.shake_256(b"DigKiwi/Reach/posthoc/v1\0"+key).digest(32*16)
    return list(struct.iter_unpack('<QQ', payload))


def load(folder, file):
    with (folder/file).open() as f:
        return list(csv.DictReader(f))


def describe(d):
    return dict(mean=float(d.mean()), wins=int((d>0).sum()), ties=int((d==0).sum()),
                losses=int((d<0).sum()), min=int(d.min()), max=int(d.max()))


def run(folder, binary):
    jobs = list(map(json.loads, gzip.open(folder/'jobs.jsonl.gz')))
    changes = [r for r in load(folder, 'decisions.csv') if int(r['changed'])]
    matched = load(folder, 'matched.csv')
    output = folder/'synthetic.jsonl.gz'
    if binary:
        for job in jobs:
            job["worlds"] = worlds(job["observed"])
        paths = calls(binary, jobs)
        data = ''.join(json.dumps(p, separators=(',', ':'))+'\n' for p in paths)
        output.write_bytes(gzip.compress(data.encode(), mtime=0))
    paths = list(map(json.loads, gzip.open(output)))
    rows, pairs = [], []
    for j,r,m,samples in zip(jobs, changes, matched, paths, strict=True):
        assert j['seed']==r['seed']==m['seed'] and r['t']==m['t']==str(j['observed']['locked'])
        assert len(samples)==len(worlds(j['observed']))
        for pair in samples:
            assert len(pair)==2
            for path, topout in pair:
                assert len(path)==20 and not topout and path==sorted(path)
        gains = np.array([[p for p,_ in pair] for pair in samples])
        pairs.append(gains)
        d = gains[:,1]-gains[:,0]
        rows.append(dict(i=r['i'],t=r['t'],alive=r['alive'],stage=r['stage'],
                         forecast=m['forecast'] if r['stage']=='7' else '',
                         original=int(m['delta']),mean15=d[:,14].mean(),
                         **describe(d[:,-1]),
                         saved13=int(((gains[:,0,-1]<13)&(gains[:,1,-1]>=13)).sum()),
                         lost13=int(((gains[:,0,-1]>=13)&(gains[:,1,-1]<13)).sum())))
    save(rows, folder/'synthetic.csv')
    results = {}
    for name, select in [('all',lambda r:True),('alive',lambda r:r['alive']=='1'),
                         ('model',lambda r:r['stage']=='7'),('veto',lambda r:r['stage']=='8')]:
        use = [select(r) for r in rows]
        part = np.array(pairs)[use]
        d = part[:,:,1]-part[:,:,0]
        avg = d.mean(axis=1)[:,-1]
        a,b = part[:,:,0,-1]>=13,part[:,:,1,-1]>=13
        stats = dict(changes=len(part),positive=int((avg>0).sum()),negative=int((avg<0).sum()),
                     worlds=d.shape[1],at15=describe(d[:,:,14]),at20=describe(d[:,:,-1]),
                     saved13=int((~a&b).sum()),lost13=int((a&~b).sum()))
        if name=='model':
            forecasts=np.array([float(r['forecast']) for r in rows if select(r)])
            stats.update(predicted=float(forecasts.mean()),
                         corr15=float(np.corrcoef(forecasts,d[:,:,14].mean(1))[0,1]))
        results[name]=stats
    (folder/'synthetic.json').write_text(json.dumps(results,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('--binary', type=Path)
    run(**vars(p.parse_args()))
