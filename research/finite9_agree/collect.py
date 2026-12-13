"""New crossed labels from the frozen first-disagreement harness."""
import sys
import json
import gzip
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

HERE=Path(__file__).resolve().parent
DATA=HERE/'data'
sys.path.insert(0,str(HERE.parent/'finite9_cross'))
import trial as cross

def source(i):
    return dict(seed=14817001001+i,stage=(0,10,40,60)[i%4])

def validate(r):
    i=r['i']
    assert r['request']['seed']==source(i)['seed']
    cross.validate(r,offset=200000000,source_offset=200000000)

def batch(lo):
    start=cross.cpu()
    ids=range(lo,lo+4)
    with ThreadPoolExecutor(4) as pool:
        rolls=list(pool.map(cross.call,map(source,ids)))
        requests=[dict(source(i),roll=[t['inputs'] for t in roll],
                       cross_worlds=[14827001001+4*i+j for j in range(4)])
                  for i,(roll,_) in zip(ids,rolls)]
        games=list(pool.map(lambda q:cross.call(q,110),requests))
    rows=[]
    for i,(roll,ticks),q,g in zip(ids,rolls,requests,games):
        r=dict(i=i,roll=roll,roll_ticks=ticks,request=q,game=g)
        validate(r)
        rows.append(r)
    with gzip.open(DATA/f'dev{lo}.jsonl.gz','wt') as f:
        for r in rows: print(json.dumps(r),file=f)
    elapsed=cross.cpu()-start
    print(lo,elapsed,flush=True)
    return elapsed

if __name__=='__main__':
    total=batch(0)
    end=16 if total<160 else 12 if total<250 else 4
    for lo in range(4,end,4):
        if total>=700: break
        total+=batch(lo)
