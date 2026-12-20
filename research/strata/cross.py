"""Enumerate residual orders crossed with independent rest-of-world samples.
Post hoc, on historical states only. No change to any prospective policy.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from itertools import permutations
import json
from pathlib import Path

import numpy as np
from panel import ARMS, games, rpc, store, lines
from study import examples, cube, U, save_csv


def collect(folder,probe):
    jobs=[]
    for s in ARMS:
        observations=dict(games(s))
        for r in examples(folder,s)[0]:
            t,i=r['t'],r['i']
            if 2<=7-t%7<=4:
                jobs.append((s,i,t,observations[i][t]['observation']))
    def one(x):
        s,i,t,o=x
        with rpc([probe]) as ask:
            _,log,_=ask(o)
        print(s,i,t,7-t%7,flush=True)
        return [s,i,t,log[:7]]
    with ThreadPoolExecutor(4) as pool:
        store(folder/'cross.jsonl.gz',list(pool.map(one,jobs)))


def parts(x):
    # axes: independent remainders, all bag permutations, challengers vs Wide
    m,p,c=x.shape
    overall=x.mean(axis=(0,1),keepdims=True)
    by_rest=x.mean(axis=1,keepdims=True)
    by_perm=x.mean(axis=0,keepdims=True)
    h=x-by_rest-by_perm+overall
    interaction=(h*h).mean()*m/(m-1)
    rest=by_rest.var(axis=0,ddof=1).mean()
    # Finite independent columns inflate differences of permutation means.
    main=((by_perm-overall)**2).mean()-interaction/m
    total=main+rest+interaction
    assert np.isclose(total,x.var(axis=1).mean()+rest)
    return dict(main=main,rest=rest,interaction=interaction,total=total,
                balanced=rest+interaction,exhaustive=p*rest)


def summarize(group):
    a=np.array([[r[k] for k in ('main','rest','interaction','total','balanced','exhaustive')]
                for r in group])
    idx=np.random.default_rng(7653).integers(len(a),size=(10000,len(a)))
    avg=np.vstack((a.mean(0),a[idx].mean(1)))
    share=avg/avg[:,3:4]
    out=dict(n=len(group))
    for j,key in enumerate(('main','rest','interaction','total','balanced','exhaustive')):
        out[key]=dict(variance=float(avg[0,j]),ratio=float(share[0,j]),
                      ci95=np.quantile(share[1:,j],[.025,.975]).tolist())
    return out


def run(folder,probe):
    if probe:
        collect(folder,probe)
    source=[r for s in ARMS for r in examples(folder,s)[0]]
    audit=lines(folder/'bag.jsonl.gz')
    old={d:cube(source,d)[0] for d in (2,8)}
    selected=[j for j,r in enumerate(source) if 2<=7-r['t']%7<=4]
    rows=[]
    for pos,(s,i,t,log) in zip(selected,lines(folder/'cross.jsonl.gz'),strict=True):
        k=7-t%7
        r=source[pos]
        assert (s,i,t)==(r['source'],r['i'],r['t']) and r['log'][:4]==log[:4]
        schedules=dict(audit[pos][1][4:6])
        perms=sorted(permutations(schedules[2][0][0]))
        for d,matrix in log[4:]:
            assert len(matrix)==24
            values=[]
            for j,block in enumerate(matrix):
                v={tuple(a):b for a,b in block}
                assert len(block)==len(v) and sorted(v)==perms
                if d in old:
                    raw,balanced,estimate=schedules[d][j]
                    assert v[tuple(raw)]==old[d][pos,j].tolist()
                    assert v[tuple(balanced)]==estimate
                values.append([v[p] for p in perms])
            x=np.array(values)@U/1000
            gap=x[:,:,1:]-x[:,:,:1]
            rows.append(dict(source=s,i=i,t=t,k=k,d=d,orders=len(perms),**parts(gap)))
    assert len(rows)==81
    result={}
    for d in (2,8,20):
        for k in [2,3,4,'all']:
            group=[r for r in rows if r['d']==d and (k=='all' or k==r['k'])]
            a=summarize(group)
            result[f'{d}/{k}']=a
            print(d,k,*(round(x['ratio'],3) for x in list(a.values())[1:]))
    save_csv(folder/'cross.csv',rows)
    (folder/'cross.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('--probe',type=Path)
    run(**vars(p.parse_args()))
