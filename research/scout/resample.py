"""Offline only. All first moves are fixed before the two replacement suffixes."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import secrets
import struct

if __package__:
    from .collect import HERE,RESEARCH,lines,store,games,rpc
else:
    from collect import HERE,RESEARCH,lines,store,games,rpc


def packets(folder):
    key=bytes.fromhex((folder/'resample.key').read_text().strip())
    assert len(key)==32
    games_by_i={i:g for study,i,g in games() if study=='sprint3'}
    seeds=json.loads((RESEARCH/'sprint3/results/draw.json').read_bytes())['seeds']
    for r in lines(folder/'branches.jsonl.gz'):
        if r['study']!='sprint3' or len(r['offers'])==1:
            continue
        i,t=r['i'],r['t']
        g=games_by_i[i]
        assert r['offers'][0][1]==g[t]['decision']['inputs']
        values=struct.unpack('<4Q',hashlib.shake_256(f'scout-reveal-v1/{i}/{t}/'.encode()+key).digest(32))
        for k,(_,inputs,_) in enumerate(r['offers'][1:],1):
            yield [i,t,k],dict(seed=seeds[i],prefix=[x['decision']['inputs'] for x in g[:t]],
                               observed=g[t]['observation'],actions=[r['offers'][0][1],inputs],
                               worlds=[values[:2],values[2:]])


def generate(folder,binary,cache):
    key=folder/'resample.key'
    if not binary:
        with key.open('x') as f:
            f.write(secrets.token_hex(32)+'\n')
        return
    jobs=list(packets(folder))
    assert len(jobs)==175
    if cache:
        cache.mkdir(exist_ok=True,parents=True)
    def batch(n):
        records=[]
        with rpc([binary,'wide']) as ask:
            for j in range(n,len(jobs),4):
                idx,request=jobs[j]
                tmp=cache/f'{j}.json' if cache else None
                sha=hashlib.sha256(json.dumps(request,sort_keys=True).encode()).hexdigest()
                if tmp and tmp.exists():
                    r=json.loads(tmp.read_bytes())
                    assert r['sha256']==sha and r['id']==idx
                else:
                    r=dict(id=idx,sha256=sha,replicates=ask(request))
                    if tmp:
                        tmp.write_text(json.dumps(r))
                assert len(r['replicates'])==2
                records.append(r)
        return records
    with ThreadPoolExecutor(4) as pool:
        records=sorted((r for group in pool.map(batch,range(4)) for r in group),key=lambda x:x['id'])
    store(folder/'resampled.jsonl.gz',records)
    print('action contrasts',len(records))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('--binary',type=Path)
    p.add_argument('--cache',type=Path)
    generate(**vars(p.parse_args()))
