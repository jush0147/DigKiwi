"""Development replay of 24 paired samples under randomized or balanced residual bags."""
import argparse
from collections import Counter
from pathlib import Path
import json
import math

import numpy as np
from panel import ARMS, games, rpc, store, lines
from study import examples, cube, U, save_csv


def mean_ci(values):
    x=np.array(values,float)
    i=np.random.default_rng(815).integers(len(x),size=(10000,len(x)))
    return dict(mean=float(x.mean()),ci95=np.quantile(x[i].mean(axis=1),[.025,.975]).tolist())


def utility(x):
    return x+2*int(x>=12)+4*int(x>=13)


def analyze(folder,probe):
    originals={}
    rows=[]
    for source in ARMS:
        data,_=examples(folder,source)
        rows+=data
        for i,turns in games(source):
            originals[source,i]=turns
    path=folder/'bag.jsonl.gz'
    if probe:
        records=[]
        with rpc([probe]) as ask:
            for r in rows:
                o=originals[r['source'],r['i']][r['t']]['observation']
                records.append(ask(o))
        store(path,records)
    stats={}
    audit=lines(path)
    narrow=cube(rows,20)[0].mean(axis=1)@U/1000
    data=[]
    for d in (2,8):
        old=cube(rows,d)[0][:,:24]
        cells=[]
        for i,(r,(decision,log,alloc)) in enumerate(zip(rows,audit,strict=True)):
            original=originals[r['source'],r['i']][r['t']]['observation']
            assert log[:4]==r['log'][:4] and alloc[0] in (64,192,768)
            assert decision['inputs']==log[alloc[-1]][3]
            k=7-r['t']%7
            assert original['hold'] and original['locked']==r['t']
            window=[original['current'],*original['next']]
            # A full bag remains exactly at a boundary. Ignore previous bag colors.
            taken=[] if k==7 else window[-(7-k):]
            remaining=sorted(j for j,c in enumerate('IOTSZJL') if c not in taken)
            assert len(remaining)==k
            matrix=dict(log[4:6])[d]
            independent,balanced,values=zip(*matrix)
            assert len(values)==24
            assert all(sorted(a)==sorted(b)==remaining for a,b in zip(independent,balanced))
            assert all(len(set(x[:k]))==k for x in balanced)
            levels=[]
            for n in range(1,k+1):
                counts=Counter(tuple(y[:n]) for y in balanced)
                nr=math.perm(k,n)
                assert len(counts)==min(24,nr)
                assert all(24//nr<=v<=math.ceil(24/nr) for v in counts.values())
                levels.append(len(counts))
            # Identical residual schedules imply identical holes and new-bag paths.
            for j,(a,b) in enumerate(zip(independent,balanced)):
                if a==b:
                    assert old[i,j].tolist()==values[j]
            x=old[i].mean(axis=0)@U/1000
            y=np.mean(values,axis=0)@U/1000
            a,b=map(int,[x.argmax(),y.argmax()])
            actual=[utility(r['wide']),*[utility(q['digs']) for q in r['results']]]
            def mse(v):
                err=v-narrow[i]
                return float(np.mean((err[1:]-err[0])**2))
            cells.append(dict(source=r['source'],i=r['i'],t=r['t'],k=k,d=d,
                distinct=len(set(map(tuple,independent))),balanced=levels[-1],old=a,new=b,
                changed=int(a!=b),reference=narrow[i,b]-narrow[i,a],wide=actual[b]-actual[a],
                mse=mse(x),balanced_mse=mse(y),mse_diff=mse(y)-mse(x),units=alloc[0],xl=alloc[-1]))
        data.extend(cells)
        for label,ks in [('all',range(1,8)),('small',[2,3,4]),('large',[5,6,7]),
                         *[(str(k),[k]) for k in range(1,8)]]:
            sub=[c for c in cells if c['k'] in ks]
            stats[f'{d}/{label}']=dict(n=len(sub),changed=sum(c['changed'] for c in sub),
                **{key:mean_ci([c[key] for c in sub]) for key in
                   ('distinct','balanced','reference','wide','mse','balanced_mse','mse_diff')})
    save_csv(folder/'bag.csv',data)
    (folder/'bag.json').write_text(json.dumps(stats,indent=2)+'\n')
    for key,g in stats.items():
        print(key,g['n'],g['changed'],*[round(g[k]['mean'],4) for k in
              ['distinct','balanced','reference','wide','mse_diff']])


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('--probe',type=Path)
    analyze(**vars(p.parse_args()))
