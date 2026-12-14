from concurrent.futures import ThreadPoolExecutor
import gzip, hashlib, json, subprocess, sys, time
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
OUT=HERE/'data'
BIN=ROOT/'target/release/examples/sol_budget_cut'
COUNTS={'dev':2,'val':16}


def file(split,i):
    return OUT/f'{split}{i:02d}.json.gz'


def seed(split,i):
    return (13932001000 if split=='dev' else 13932002000)+i


def run(split,i,compare):
    path=file(split,i)
    assert compare or not path.exists()
    raw=subprocess.check_output([BIN,'roots',str(seed(split,i))],cwd=ROOT)
    result=json.loads(raw)
    if compare:
        saved=json.load(gzip.open(path))
        for k in ('prefix','results','seed'):
            assert result[k]==saved[k]
    else:
        path.write_bytes(gzip.compress(raw,compresslevel=6,mtime=0))
    print(split,i,len(result['prefix']),result['prefix'][-1]['choice'],
          round(result['cpu_ns']/1e9,3),flush=True)


if __name__=='__main__':
    assert __debug__
    assert hashlib.sha256((ROOT/'models/spatial_bc4.txt').read_bytes()).hexdigest()=='d99ae1f07e629e95e115f30fb3e46fecee20eb3d14c5b9e2a94dc52da1238412'
    start=time.monotonic()
    split=sys.argv[1]
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(lambda i:run(split,i,'--compare' in sys.argv),range(1,COUNTS[split]+1)))
    print('wall',time.monotonic()-start)
