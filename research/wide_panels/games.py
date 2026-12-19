"""Fresh ff9b9571 wide_v2 Runner processes. No path is fed into play."""
from concurrent.futures import ProcessPoolExecutor
import gzip
import json
from pathlib import Path
import resource
import subprocess
import sys
import time

from panels import HERE,save,sha
import replay

CODES = dict(zip('Left Right CW CCW Rot180 SD HD Hold'.split(),b'LRCW2SHO'))
TARGETS = (175,170,167,166,165,161,160,159)


def load(path):
    return json.loads(path.read_bytes())


def cpu():
    return sum(t.ru_utime+t.ru_stime for t in map(resource.getrusage,
               [resource.RUSAGE_SELF,resource.RUSAGE_CHILDREN]))


def route(moves):
    value=0xcbf29ce484222325
    for m in moves:
        for k in [CODES[key] for key in m['decision']['inputs']]+[10]:
            value=((value^k)*0x100000001b3)%(1<<64)
    return f'{value:016x}'


def metrics(records):
    *moves,end=records
    def digs(t):
        return 100-moves[t]['observation']['remaining'] if t<len(moves) else end['cleared']
    return dict(end,route=route(moves),keys=sum(len(r['decision']['inputs']) for r in moves),
                **{f'd{t}':digs(t) for t in [6,12,24,56,88,112,140,150,159,161]})


def run(binary, seed):
    raw=subprocess.check_output([binary,'--strategy','wide_v2','--seed',seed,'--trace'])
    records=list(map(json.loads,raw.splitlines()))
    assert records[-1]['seed']==seed
    replay.check(records)
    return records,gzip.compress(raw,mtime=0)


def job(args):
    directory,binary,spec,exe_sha=args
    tag=spec['panel']+str(spec['index'])
    meta,path=directory/(tag+'.json'),directory/(tag+'.jsonl.gz')
    if meta.exists():
        old=load(meta)
        assert old['spec']==spec and old['sha256']==sha(path.read_bytes()) and old['runner']==exe_sha
        return old
    start,before=time.time(),cpu()
    records,blob=run(binary,spec['seed'])
    save(path,blob)
    result=dict(spec=spec,game=metrics(records),sha256=sha(blob),runner=exe_sha,
                start=start,end=time.time(),cpu_s=cpu()-before)
    save(meta,result)
    return result


def saved():
    meta=load(HERE/'panels.json')
    return [g for p in 'AB' for g in meta[p]['saved']]


def batch(directory,binary,items,workers):
    assert __debug__ and len({(g['panel'],g['index']) for g in items})==len(items)
    digest=sha(binary.read_bytes())
    with ProcessPoolExecutor(workers) as pool:
        for i,r in enumerate(pool.map(job,[(directory,binary,g,digest) for g in items])):
            print(i,r['spec']['panel'],r['game']['seed'],r['game']['pieces'],round(r['cpu_s'],2),flush=True)


if __name__=='__main__':
    batch(Path(sys.argv[1]),Path(sys.argv[2]),saved(),int(sys.argv[3]))
