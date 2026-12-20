"""Historical candidates only. Match public input lists, never infer a missing score."""
import argparse
import csv
import json
from pathlib import Path
from paired import OLD,packets,rpc,store,lines


def match(log,inputs):
    return next(((j,gap,shared) for j,gap,shared,keys in log if j and keys==inputs), (0,None,None))


def run(folder,binary):
    jobs=list(packets(OLD))
    file=folder/'prefix.jsonl.gz'
    observations={(i,t):job['observed'] for (i,t,k),job in jobs}
    if binary:
        with rpc([binary]) as ask:
            store(file,[[i,t,*ask(o)] for (i,t),o in observations.items()])
    probes={(i,t):(play,log,allocation) for i,t,play,log,allocation in lines(file)}
    assert probes.keys()==observations.keys()
    offers={(r['i'],r['t']):r['offers'] for r in lines(OLD/'branches.jsonl.gz') if r['study']=='sprint3'}
    rows=[]
    for (i,t,k),job in jobs:
        play,log,allocation=probes[i,t]
        j,gap,shared=match(log,job['actions'][1])
        f=offers[i,t][k][2]
        group='missing' if shared is None or shared<0 else 'high' if shared>=600 else 'low'
        rows.append(dict(i=i,t=t,offer=k,rank=j,gap=gap,shared=shared,group=group,
                         tie=int(f[4:7]==[0,0,0]) if f else None,
                         changed=int(play['inputs']==job['actions'][1])))
    with (folder/'prefix.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    from collections import Counter
    print(len(probes),Counter(r['group'] for r in rows),Counter(a[0] for _,_,a in probes.values()))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('--binary',type=Path)
    run(**vars(p.parse_args()))
