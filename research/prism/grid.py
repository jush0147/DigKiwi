"""Replay the first eligible change in four new futures outside the player."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
import hashlib
import json
from pathlib import Path
import struct
from zipfile import ZipFile

from development import match
from draw import HERE,N,name
from check import base
from sub160.score import stop
from scout.collect import lines,rpc,store

ARMS=('scout','prism')


def cases(folder,raw=None):
    data=json.loads((folder/'draw.json').read_bytes())
    key=bytes.fromhex(data['diagnostic_key'])
    assert len(key)==32 and len(data['seeds'])==N
    with nullcontext() if raw else ZipFile(folder/'games.zip') as z:
        for i,seed in enumerate(data['seeds']):
            def read(arm):
                f=name(i,arm)
                blob=(raw/f).read_bytes() if raw else z.read(f)
                return base.pack.split(blob,seed,arm)[0]
            w=read('wide')
            for arm in ARMS:
                s=read(arm)
                t=base.first(w,s)
                if t is None or t>=min(stop(w),stop(s)) or t>117 or t+42>=min(len(w),len(s)):
                    continue
                o=w[t]['observation']
                assert o==s[t]['observation'] and o['hold'] and len(o['next'])==5
                p,q,h,k=struct.unpack('<4Q',hashlib.shake_256(f'prism-v1/{i}/{t}/'.encode()+key).digest(32))
                job=dict(seed=seed,prefix=[x['decision']['inputs'] for x in w[:t]],observed=o,
                         actions=[x[t]['decision']['inputs'] for x in (w,s)],
                         worlds=[[v,u] for v in (p,q) for u in (h,k)])
                yield [i,arm,t],job,s[t]['decision']


def collect(folder,host,probe,cache=None,raw=None):
    items=list(cases(folder,raw))
    if cache:
        cache.mkdir(exist_ok=True,parents=True)
    def batch(offset):
        results=[]
        with rpc([host]) as simulate, rpc([probe]) as decide:
            for idx,job,_ in items[offset::4]:
                digest=hashlib.sha256(json.dumps(job,sort_keys=True).encode()).hexdigest()
                dest=cache/f'{digest}.json' if cache else None
                if dest and dest.exists():
                    v=json.loads(dest.read_bytes())
                else:
                    v=dict(sha256=digest,probe=decide(job['observed']),history=simulate(job))
                    if dest:
                        tmp=dest.with_suffix('.partial')
                        tmp.write_text(json.dumps(v))
                        tmp.replace(dest)
                assert digest==v['sha256']
                results.append(dict(v,id=idx))
                print(*idx,flush=True)
        return results
    with ThreadPoolExecutor(4) as pool:
        out=sorted((r for chunk in pool.map(batch,range(4)) for r in chunk),key=lambda r:r['id'])
    store(folder/'grid.jsonl.gz',out)


def check(folder,raw=None):
    out=[]
    items=sorted(cases(folder,raw),key=lambda x:x[0])
    with rpc(['node',HERE/'grid.mjs']) as verify:
        for (idx,job,choice),v in zip(items,lines(folder/'grid.jsonl.gz'),strict=True):
            i,arm,t=idx
            assert v['id']==idx and v['sha256']==hashlib.sha256(json.dumps(job,sort_keys=True).encode()).hexdigest()
            play,log,flags=v['probe']
            rank,gap,shared=match(log,job['actions'][1])
            if arm=='prism':
                assert flags[0]==2 and play==choice and rank==flags[1] and gap==flags[2]
                assert 0<=shared<600 and gap<=220
                assert sum(j==0 for j,*_ in log)==flags[3]
            info=dict(i=i,arm=arm,locked=t,rank=rank,gap=gap,shared=shared)
            assert len(v['history'])==4
            assert verify(dict(root=job['observed'],actions=job['actions'],grid=v['history']))==160
            for j,(a,b) in enumerate(v['history']):
                assert len(a)==len(b)==20
                merged=next((k+1 for k,(x,y) in enumerate(zip(a,b)) if x[0]==y[0]),0)
                if merged:
                    assert a[merged-1:]==b[merged-1:]
                out.append(dict(info,pieces=j//2,holes=j%2,wide=a[-1][1],single=b[-1][1],merged=merged))
    base.report.save_csv(folder/'grid.csv',out)
    print('forks',len(items),'contrasts',len(out),'locks',40*len(out))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    for opt in ('host','probe','cache','raw'):
        p.add_argument('--'+opt,type=Path)
    args=p.parse_args()
    if args.host:
        assert args.probe
        collect(**vars(args))
    check(args.folder,args.raw)
