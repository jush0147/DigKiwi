"""Recover exact public reunions of every Scout offer under both replacement futures."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from scout.collect import lines,store,rpc
from scout.resample import packets
OLD=HERE.parent/'scout/development'


def run(folder,binary,cache):
    archive=folder/'conditional.jsonl.gz'
    jobs=list(packets(OLD))
    prior={tuple(r['id']):r for r in lines(OLD/'resampled.jsonl.gz')}
    assert len(prior)==len(jobs)==175
    if binary:
        if cache:
            cache.mkdir(exist_ok=True)
        def shard(k):
            data=[]
            with rpc([binary]) as ask:
                for j in range(k,len(jobs),4):
                    idx,job=jobs[j]
                    tmp=cache/f'{j}.json' if cache else None
                    if tmp and tmp.exists():
                        r=json.loads(tmp.read_bytes())
                    else:
                        r=dict(id=idx,history=ask(job))
                        if tmp:
                            tmp.write_text(json.dumps(r))
                    assert idx==r['id']
                    data.append(r)
            return data
        with ThreadPoolExecutor(4) as pool:
            records=sorted((r for part in pool.map(shard,range(4)) for r in part),key=lambda r:r['id'])
        store(archive,records)
    with (OLD/'repeatability.csv').open() as f:
        info={(int(r['i']),int(r['t']),int(r['offer'])):r for r in csv.DictReader(f)}
    results=[]
    for (idx,job),r in zip(sorted(jobs,key=lambda x:x[0]),lines(archive),strict=True):
        assert r['id']==idx
        old=prior[tuple(idx)]
        assert old['sha256']==sha256(json.dumps(job,sort_keys=True).encode()).hexdigest()
        original=info[tuple(idx)]
        row=dict(i=idx[0],t=idx[1],offer=idx[2],r0=original['reunion'] or 0)
        for w,((a,b),paths) in enumerate(zip(r['history'],old['replicates'],strict=True),1):
            assert len(a)==len(b)==20
            for branch,(digs,top) in zip([a,b],paths,strict=True):
                assert not top and digs==[s[1] for s in branch]
                assert all(len(s[0]['next'])==5 for s in branch)
            t=next((t for t,(x,y) in enumerate(zip(a,b)) if x[0]==y[0]),None)
            if t is not None:
                assert a[t:]==b[t:]
            row[f'r{w}']=0 if t is None else t+1
        results.append(row)
    with (folder/'reunion.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(results[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(results)
    print('matched',len(results),'offers in two replacement worlds')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('--binary',type=Path)
    p.add_argument('--cache',type=Path)
    run(**vars(p.parse_args()))
