"""Export proposals from public spawns, then play each challenger under a fixed continuation."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import gzip
import json
from pathlib import Path
import subprocess
from zipfile import ZipFile

HERE=Path(__file__).resolve().parent
RESEARCH=HERE.parent
STUDIES=('convert','relay','sub160','sprint3')
JOBS=4

def lines(p):
    return list(map(json.loads,gzip.open(p)))

def store(path,rows):
    payload=b''.join(json.dumps(r,separators=(',',':')).encode()+b'\n' for r in rows)
    path.write_bytes(gzip.compress(payload,mtime=0))

@contextmanager
def rpc(cmd):
    with subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE) as proc:
        def ask(row):
            proc.stdin.write(json.dumps(row).encode()+b'\n')
            proc.stdin.flush()
            return json.loads(proc.stdout.readline())
        try:
            yield ask
        finally:
            proc.stdin.close()
            assert proc.wait()==0


def legacy(folder,probe):
    jobs=lines(RESEARCH/'convert/development/jobs.jsonl.gz')
    signals=lines(RESEARCH/'convert/development/signals.jsonl.gz')
    def group(j):
        out=[]
        with rpc([probe]) as ask:
            for i in range(j,len(jobs),JOBS):
                job=jobs[i]
                _,offers=ask(job['observed'])
                assert offers[0][1]==job['actions'][0]
                flux=next(x for x in offers[1:] if x[0]&1)
                assert flux[1]==job['actions'][1]
                assert flux[2][:7]==signals[i][1:] if signals[i][0] else flux[2] is None
                out.append([i,flux[2]])
        return out
    with ThreadPoolExecutor(JOBS) as pool:
        features=sorted(row for group in pool.map(group,range(JOBS)) for row in group)
    store(folder/'legacy.jsonl.gz',features)
    print('verified archived features',len(features),flush=True)


def games():
    seeds=set()
    for study in STUDIES:
        root=RESEARCH/study/'results'
        arm='wide_v2' if study=='sprint3' else 'wide'
        with ZipFile(root/'games.zip') as z:
            for i,seed in enumerate(json.loads((root/'draw.json').read_bytes())['seeds']):
                assert seed not in seeds
                seeds.add(seed)
                *game,end=map(json.loads,gzip.decompress(z.read(f'{i:03}-{arm}.jsonl.gz')).splitlines())
                assert end['status']=='finish' and end['seed']==seed
                yield study,i,game


def slots(i):
    return (8+(7*i)%24,32+(11*i)%24,56+(13*i)%64)


def generate(folder,probe,binary,cache):
    jobs=list(games())
    cached={} if binary else {(d['study'],d['i'],d['t']):d for d in lines(folder/'branches.jsonl.gz')}
    def group(j):
        outputs=[]
        cmd=['node',HERE/'fork.mjs','wide']+([binary] if binary else [])
        with rpc([probe]) as ask, rpc(cmd) as branch:
            for idx in range(j,len(jobs),JOBS):
                study,i,game=jobs[idx]
                wide=[m['observation'] for m in game]
                for t in slots(i):
                    path=cache/f'{study}-{i}-{t}.json' if cache else None
                    if path and path.exists():
                        outputs.append(json.loads(path.read_bytes()))
                        continue
                    _,offers=ask(wide[t])
                    assert offers and offers[0][1]==game[t]['decision']['inputs'],(study,i,t,offers)
                    row=dict(study=study,i=i,t=t,offers=offers,wide=wide[t]['remaining']-wide[t+20]['remaining'],results=[])
                    for k,(_,keys,_) in enumerate(offers[1:]):
                        request=dict(wide=wide,path=[[wide[t],keys]],horizon=t+20)
                        if not binary:
                            request['replay']=cached[study,i,t]['results'][k]['turns']
                        out=branch(request)
                        assert out['locked']==t+20 and len(out['turns'])==19
                        out['digs']=wide[t]['remaining']-out['remaining'][-1]
                        r=out['reunion']
                        if r is not None:
                            assert out['turns'][r-1:]==[u['decision'] for u in game[t+r:t+20]]
                        row['results'].append(out)
                    if path:
                        path.write_text(json.dumps(row))
                    outputs.append(row)
                if idx%40==0: print(idx,len(jobs),flush=True)
        return outputs
    with ThreadPoolExecutor(JOBS) as pool:
        rows=sorted((r for group in pool.map(group,range(JOBS)) for r in group),
                    key=lambda r:(r['study'],r['i'],r['t']))
    if binary:
        store(folder/'branches.jsonl.gz',rows)
    else:
        assert rows==lines(folder/'branches.jsonl.gz')
    print('positions',len(rows),'extra continuations',sum(len(x['results']) for x in rows),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('probe',type=Path)
    p.add_argument('--binary',type=Path)
    p.add_argument('--cache',type=Path)
    p.add_argument('--skip-legacy',action='store_true')
    args=p.parse_args()
    if not args.skip_legacy:
        legacy(args.folder,args.probe)
    generate(args.folder,args.probe,args.binary,args.cache)
