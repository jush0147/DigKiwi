import gzip,json,sys,subprocess,os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
CACHE=Path(os.environ.get("PAIR_CACHE","/tmp/paired139"))
DATA=HERE/'data'
ARMS=['screen','plain160']


def case(i):
    return dict(seed=13917001001+i,stage=[0,10,40,60][i%4])


def call(job):
    i,j,a=job
    path=CACHE/f'{i}_{j}_{a}.json'
    if path.exists():
        return json.loads(path.read_text())
    req=case(i)
    if j>=0:
        roll,_=call((i,-1,-1))
        req.update(finite_only=True,roll=[t['inputs'] for t in roll],arm=ARMS[a],world=13927001001+20*i+j)
    p=subprocess.run(['prlimit','--cpu=90:91','--',ROOT/'target/release/examples/full_cheese','--projection'],
                     cwd=ROOT,text=True,input=json.dumps(req),capture_output=True,timeout=200)
    assert p.returncode==0,(job,p.stderr)
    r=json.loads(p.stdout)
    path.write_text(p.stdout)
    return r


def run(start,end):
    CACHE.mkdir(exist_ok=True)
    with ThreadPoolExecutor(4) as pool:
        for i0 in range(start,end,4):
            ids=range(i0,i0+4)
            list(pool.map(call,[(i,-1,-1) for i in ids]))
            print('entries',i0,flush=True)
            batch=[]
            for i in ids:
                roll,ticks=call((i,-1,-1))
                rs=list(pool.map(call,[(i,j,a) for j in range(20) for a in range(2)]))
                ticks+=sum(r['ticks'] for r in rs)
                n=sum([t['inputs'] for t in a['finite']]!=[t['inputs'] for t in b['finite']]
                      for a,b in zip(rs[::2],rs[1::2]))
                print(i,ticks/100,n,flush=True)
                batch.append(dict(i=i,**case(i),roll=roll,arms=rs,ticks=ticks,diverged=n))
            with gzip.open(DATA/f'batch{i0}.jsonl.gz','wt') as f:
                for r in batch:
                    print(json.dumps(r,separators=(',',':')),file=f)


if __name__=='__main__':
    run(*map(int,sys.argv[1:]))
