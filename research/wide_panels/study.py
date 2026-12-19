"""Independent, resumable shards. CLI paths are relative to the repository root."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import gzip
import json
from pathlib import Path
import random
import struct
import subprocess
import time

import games
from games import cpu, load
from panels import HERE, N, SHARDS, SIZE, save, sha, shard
from preflight import EXE, binaries, env

GATES=[(0,234),(9,2900),(16,6650),(26,12300),(40,20900),(56,30300),(76,41700),(96,53500),(112,63200)]
PASS=len(GATES)
META=load(HERE/'panels.json')
JOBS=[p+f'{j:02}' for j in range(SHARDS) for p in 'AB']


def limits(tag):
    assert tag in JOBS
    start=int(tag[1:])*SIZE
    return start,start+SIZE


def panel_block(tag):
    return shard(META[tag[0]],tag[0],int(tag[1:]))


def check(raw):
    stages=raw[:SIZE]
    entries=json.loads(raw[SIZE:])
    by_id={r['i']:r for r in entries}
    assert len(by_id)==len(entries)==SIZE-stages.count(0) and max(stages)<=PASS
    for i,r in by_id.items():
        g=r['stage']
        m=r['marks']
        assert 0<=i<SIZE and g==stages[i]>0 and len(m)==min(g,PASS-1)
        assert r['a']>=GATES[0][1] and r['moves']==[]
        assert r['locks']==m[-1][0]==r['path'].count('H') and r['digs']==m[-1][1]
        for j,(t,d,s) in enumerate(m,1):
            assert t==GATES[j][0] and (s<GATES[j][1])==(j==g)
            assert 0<=d<=t
    return [stages.count(k) for k in range(PASS+1)],sum(r['locks'] for r in entries)


def unit(args):
    directory,binary,environment,tag=args
    header=directory/(tag+'.json')
    output=directory/(tag+'.bin.gz')
    lo,hi=limits(tag)
    spec=dict(tag=tag,panel=tag[0],begin=lo,end_exclusive=hi,input=META[tag[0]]['shards'][int(tag[1:])])
    if header.exists():
        old=load(header)
        raw=gzip.decompress(output.read_bytes())
        assert old['spec']==spec and old['sha256']==sha(raw)
        assert old['env']==environment and check(raw)==(old['counts'],old['locks'])
        return old
    start,before=time.time(),cpu()
    src=panel_block(tag)
    t=cpu()
    raw=subprocess.check_output([binary,'screen'],input=src)
    elapsed=cpu()-t
    counts,locks=check(raw)
    save(output,gzip.compress(raw,compresslevel=6,mtime=0))
    result=dict(spec=spec,start=start,counts=counts,locks=locks,env=environment,
                sha256=sha(raw),screen_cpu_s=elapsed,cpu_s=cpu()-before,end=time.time())
    save(header,result)
    return result


def screen(root,workers,jobs):
    pre=load(root/'check/preflight.json')
    b=root/'native/release'
    assert env()==pre['env'] and binaries(b)==pre['builds'][0]
    cfg=dict(pre['env'],binaries=pre['builds'][0],rustflags=pre['flags'][0],preflight=sha(
        (root/'check/preflight.json').read_bytes()))
    assert set(jobs)<=set(JOBS) and len(set(jobs))==len(jobs)
    with ProcessPoolExecutor(workers) as pool:
        for r in pool.map(unit,[(root/'shards',b/EXE,cfg,j) for j in jobs]):
            print(r['spec']['tag'],r['counts'],r['locks'],round(r['cpu_s'],3),flush=True)


def select(panel,stages):
    # Simple random samples of first failures. Include history cases in
    # the sampling frame and deduplicate the union AFTER drawing.
    assert len(stages)==N and max(stages)<=PASS
    out={}
    for k in range(PASS+1):
        n=stages.count(k)
        rng=random.Random(f'wide-v2-panels-v1/{panel}/{k}')
        size=n if k==PASS else min(n,32 if k==0 else 12)
        ranks=sorted(rng.sample(range(n),size))
        i=-1
        if k==0:
            # Loop over offsets (overwhelmingly stage 0) in C via counts.
            for rank in ranks:
                i=rank
                while True:
                    gap=rank+1-stages.count(0,0,i+1)
                    if not gap:break
                    i+=gap
                assert stages[i]==0
                out[i]='audit'
        else:
            j=-1
            for rank in ranks:
                while j<rank:
                    i=stages.index(k,i+1)
                    j+=1
                out[i]='pass' if k==PASS else 'audit'
    return out


def schedule(root):
    result=[]
    for p in 'AB':
        stages=bytearray()
        for j in range(SHARDS):
            name=p+f'{j:02}'
            rec=load(root/'shards'/(name+'.json'))
            buf=gzip.decompress((root/'shards'/(name+'.bin.gz')).read_bytes())
            assert rec['spec']['tag']==name and sha(buf)==rec['sha256']
            stages.extend(buf[:SIZE])
        sel=select(p,stages)
        prev={x['index'] for x in META[p]['saved']}
        for j in sorted({i//SIZE for i in sel}):
            raw=shard(META[p],p,j)
            for i,reason in sorted(sel.items()):
                if i//SIZE==j:
                    result.append(dict(panel=p,index=i,reason=reason,stage=stages[i],history=i in prev,
                                       seed=str(struct.unpack_from('<Q',raw,(i%SIZE)*8)[0])))
    save(root/'selection.json',result)
    return result


def finalists(root,workers):
    selected=schedule(root)
    games.batch(root/'complete',root/'native/release/digkiwi-play',selected,workers)


def confirm(root,workers):
    # Separate generic-build Runner for every <=175, every pass and each
    # earlier record-holder seed. Inputs consist solely of policy and seed.
    items={}
    for area in ['saved','complete']:
        for file in sorted((root/area).glob('*.json')):
            r=load(file)
            s=r['spec']
            if (r['game']['pieces']<=175 or s['reason']=='pass' or
                s['seed'] in ('15818451016100473251','4178226060909997688')):
                items[s['seed']]=dict(panel=s['panel'],seed=s['seed'],index=s['index'],reason='confirm')
    games.batch(root/'confirm',root/'generic/release/digkiwi-play',list(items.values()),workers)


if __name__=='__main__':
    assert __debug__
    parser=argparse.ArgumentParser()
    parser.add_argument('root',type=Path)
    parser.add_argument('phase',choices=['screen','finish','confirm','all'])
    parser.add_argument('--workers',type=int,default=4)
    parser.add_argument('--only',nargs='+',choices=JOBS)
    a=parser.parse_args()
    if a.only:
        assert a.phase=='screen'
    if a.phase in ('screen','all'):
        screen(a.root,a.workers,a.only or JOBS)
    if a.phase in ('finish','all'):
        finalists(a.root,a.workers)
    if a.phase in ('confirm','all'):
        confirm(a.root,a.workers)
