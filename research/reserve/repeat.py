"""Follow-up on a previously examined subset. Never pool these with fresh openings."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256,shake_256
import json
from pathlib import Path
import secrets
import struct
import subprocess
import numpy as np
from intervene import data,nominate,packet,digest,rpc,lines,store,HERE,utility,interval,base

K=16


def offer_set(folder):
    records=lines(folder/'pairs.jsonl.gz')
    return [c['i'] for c in records if c['t'] is not None and c['probes'][-1][1][2][0]==2]


def draw(folder):
    assert not subprocess.check_output(['git','status','--porcelain'])
    rev=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
    ids=offer_set(folder)
    assert len(ids)==13
    with (folder/'repeat-key.json').open('x') as f:
        json.dump(dict(freeze=rev,ids=ids,worlds=K,key=secrets.token_hex(32),
                       source=sha256((folder/'pairs.jsonl.gz').read_bytes()).hexdigest()),f,indent=2)
        f.write('\n')


def jobs(folder):
    info=json.loads((folder/'repeat-key.json').read_bytes())
    assert info['ids']==offer_set(folder) and info['worlds']==K
    assert info['source']==sha256((folder/'pairs.jsonl.gz').read_bytes()).hexdigest()
    key=bytes.fromhex(info['key'])
    records=lines(folder/'pairs.jsonl.gz')
    used=set()
    for i,g,m in data(folder):
        if i not in info['ids']:
            continue
        case=records[i]
        t,(_,log,vote)=case['probes'][-1]
        actions=nominate(log,vote,g[t]['decision']['inputs'])
        job=packet(i,t,g,actions,m)
        assert case['sha256']==digest(job)
        for j in range(K):
            p,h=struct.unpack('<QQ',shake_256(f'reserve-recheck/{i}/{t}/{j}/'.encode()+key).digest(16))
            assert p!=h and used.isdisjoint({p,h})
            used.update({p,h})
            yield i,j,dict(job,worlds=[[p,h]])


def run(folder,host,cache):
    tasks=list(jobs(folder))
    cache.mkdir(parents=True,exist_ok=True)
    def shard(index):
        with rpc([host]) as simulate:
            for i,j,job in tasks[index::4]:
                f=cache/digest(job)
                if f.exists():
                    continue
                (pair,)=simulate(job)
                tmp=f.with_suffix('.partial')
                tmp.write_text(json.dumps([i,j,digest(job),pair]))
                tmp.replace(f)
                print(i,j,flush=True)
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(shard,range(4)))
    store(folder/'repeat.jsonl.gz',[json.loads((cache/digest(job)).read_bytes()) for i,j,job in tasks])


def analyze(folder):
    rows=[]
    with rpc(['node',HERE.parent/'prism/grid.mjs']) as check:
        for (i,j,job),(x,y,d,pair) in zip(jobs(folder),lines(folder/'repeat.jsonl.gz'),strict=True):
            assert (i,j,digest(job))==(x,y,d)
            assert check(dict(root=job['observed'],actions=job['actions'],grid=[pair]))==40
            a,b=(path[-1][1] for path in pair)
            rows.append(dict(i=i,j=j,wide=a,challenger=b,digs=b-a,utility=utility(b)-utility(a)))
    base.report.save_csv(folder/'repeat.csv',rows)
    assert len(rows)==13*K
    rng=np.random.default_rng(378)
    group=rng.integers(13,size=(10000,13))
    within=rng.integers(K,size=(10000,13,K))
    out=dict(n=13,worlds=K,transitions=40*len(rows))
    for k in ('utility','digs'):
        x=np.array([r[k] for r in rows]).reshape(13,K)
        a=x.mean(1)
        mc=x[np.arange(13)[None,:,None],within].mean((1,2))
        out[k]=dict(by_opening=a.tolist(),openings=interval(a,group),
                    conditional_ci95=np.quantile(mc,[.025,.975]).tolist(),
                    positive=int((a>0).sum()),negative=int((a<0).sum()))
    (folder/'recheck.json').write_text(json.dumps(out,indent=2)+'\n')
    print(out)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('--draw',action='store_true')
    p.add_argument('--host',type=Path)
    p.add_argument('--cache',type=Path)
    a=p.parse_args()
    if a.draw:
        draw(a.folder)
    else:
        if a.host:
            run(a.folder,a.host,a.cache)
        analyze(a.folder)
