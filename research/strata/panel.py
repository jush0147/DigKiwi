"""Four fixed legal roots. Keep selection draws and evaluation outcomes disjoint."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import gzip
import json
from pathlib import Path
import sys
from zipfile import ZipFile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from scout.collect import rpc,lines,store
ARMS=('scout','prism')


def games(source):
    folder=HERE.parent/source/'results'
    with ZipFile(folder/'games.zip') as z:
        for i,seed in enumerate(json.loads((folder/'draw.json').read_bytes())['seeds']):
            *game,end=map(json.loads,gzip.decompress(z.read(f'{i:03}-wide.jsonl.gz')).splitlines())
            assert end['seed']==seed and end['status']=='finish'
            yield i,game


def slots(i):
    return [10+(37*i+23*j)%90 for j in range(10)]


def generate(folder,source,probe,binary,cache):
    saved=folder/(source+'.jsonl.gz')
    jobs=list(games(source))
    if cache:
        cache.mkdir(exist_ok=True,parents=True)
    stored=None if probe else lines(saved)
    def shard(k):
        records=[]
        cmd=['node',HERE.parent/'scout/fork.mjs','wide']+([binary] if binary else [])
        from contextlib import nullcontext
        with rpc([probe]) if probe else nullcontext() as inspect, rpc(cmd) as follow:
            for i,turns in jobs[k::4]:
                f=cache/f'{source}-{i}.json' if cache else None
                if f and f.exists():
                    record=json.loads(f.read_bytes())
                    assert record['i']==i and record['source']==source
                    records.append(record)
                    continue
                wide=[t['observation'] for t in turns]
                row=dict(source=source,i=i,t=None)
                for t in slots(i):
                    if inspect:
                        decision,log,_=inspect(wide[t])
                        if not log:
                            assert decision==turns[t]['decision']
                            continue
                        assert len(log)>=9,(source,i,t,len(log))
                        log=log[:9]  # grid was built before the policy was fitted
                    else:
                        if t!=stored[i]['t']:
                            continue
                        log=stored[i]['log']
                    roots=[c[3] for c in log[:4]]
                    assert roots[0]==turns[t]['decision']['inputs'] and len(set(map(tuple,roots)))==4
                    assert [e[0] for e in log[4:]]==[2,4,8,16,20]
                    results=[]
                    for j,keys in enumerate(roots[1:]):
                        request=dict(wide=wide,path=[[wide[t],keys]],horizon=t+20)
                        if not binary:
                            request['replay']=stored[i]['results'][j]['turns']
                        v=follow(request)
                        assert v['locked']==t+20 and len(v['turns'])==19
                        r=v['reunion']
                        if r:
                            assert v['turns'][r-1:]==[m['decision'] for m in turns[t+r:t+20]]
                        v['digs']=wide[t]['remaining']-v['remaining'][-1]
                        results.append(v)
                    row.update(t=t,log=log,wide=wide[t]['remaining']-wide[t+20]['remaining'],results=results)
                    break
                if f:
                    tmp=f.with_suffix('.tmp')
                    tmp.write_text(json.dumps(row))
                    tmp.replace(f)
                records.append(row)
                if probe:
                    print(source,i,row['t'],flush=True)
        return records
    with ThreadPoolExecutor(4) as pool:
        records=sorted([r for chunk in pool.map(shard,range(4)) for r in chunk],key=lambda r:r['i'])
    assert len(records)==len(jobs)==60
    if probe:
        store(saved,records)
    else:
        assert stored==records
    print('complete',source,len(records),sum(r['t'] is not None for r in records),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('source',choices=ARMS)
    for key in ('probe','binary','cache'):
        p.add_argument('--'+key,type=Path)
    args=p.parse_args()
    assert bool(args.probe)==bool(args.binary)
    generate(**vars(args))
