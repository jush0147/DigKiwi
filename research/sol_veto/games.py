"""Collect the frozen, unmodified policy up to the safe stop. Run from repo clone."""
import gzip, json, hashlib, resource, subprocess, sys, time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
DATA=HERE/'data'
BIN=ROOT/'target/release/examples/sol_budget_cut'
N={'dev':4,'val':16}


def write(path,x):
    with path.open('xb') as f:
        f.write(gzip.compress(json.dumps(x,separators=(',',':')).encode(),mtime=0))


def run(split,i):
    seed=(13972001000 if split=='dev' else 13972002000)+i
    r=json.loads(subprocess.check_output([BIN,'veto-game',str(seed)],cwd=ROOT))
    assert r['seed']==seed and r['cut']
    dest=DATA/f'{split}{i:02}.json.gz'
    if '--compare' in sys.argv:
        old=json.load(gzip.open(dest))
        assert all(r[k]==old[k] for k in r if k not in ('check_ns','cpu_ns','wall'))
    else:
        write(dest,r)
    print(seed,r['locks'],r['r'],r['why'],round(r['cpu_ns']/1e9,3),flush=True)


if __name__=='__main__':
    assert __debug__
    assert hashlib.sha256((ROOT/'models/spatial_bc4.txt').read_bytes()).hexdigest()=='d99ae1f07e629e95e115f30fb3e46fecee20eb3d14c5b9e2a94dc52da1238412'
    split=sys.argv[1]
    start=time.monotonic()
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(lambda i:run(split,i),range(1,N[split]+1)))
    u=resource.getrusage(resource.RUSAGE_CHILDREN)
    stats=dict(process_cpu=u.ru_utime+u.ru_stime,wall=time.monotonic()-start)
    print(stats)
    if '--compare' not in sys.argv:
        (DATA/f'{split}_cost.json').write_text(json.dumps(stats,indent=2)+'\n')
