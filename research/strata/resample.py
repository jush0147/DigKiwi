"""Does variance reduction change action quality at 24 scenarios per root?
Post hoc simulation on the finite historical factorial. Two external checks.
"""
import argparse
import json
from pathlib import Path
import numpy as np

from panel import ARMS,lines
from study import examples,cube,U,save_csv

REPS=4096


def run(folder):
    rows=[r for s in ARMS for r in examples(folder,s)[0]]
    idx={(r['source'],r['i'],r['t']):j for j,r in enumerate(rows)}
    held=cube(rows,20)[0].mean(1)@U/1000
    rng=np.random.default_rng(57107)
    table=[]
    for s,i,t,log in lines(folder/'cross.jsonl.gz'):
        j=idx[s,i,t]
        a=np.array([rows[j]['wide'],*[v['digs'] for v in rows[j]['results']]])
        actual=a+2*(a>=12)+4*(a>=13)
        p=len(log[4][1][0])
        assert 24%p==0
        # Sample with replacement within each empirical remainder distribution.
        # Rest indices are common to the first two schedules. The exhaustive
        # schedule uses the first of each block and repeats it for every order.
        rest=rng.integers(24,size=(REPS,24))
        bag=rng.integers(p,size=(REPS,24))
        fixed=np.arange(24)%p
        block=rest[:,np.arange(24)//p*p]
        for d,matrix in log[4:]:
            x=np.array([[v for _,v in sorted(row)] for row in matrix])@U/1000
            mu=x.mean(axis=(0,1))
            delta=mu[1:]-mu[0]
            picks={}
            for label,r,b in [('iid',rest,bag),('balanced',rest,fixed),('exhaustive',block,fixed)]:
                estimate=x[r,b].mean(axis=1)
                gap=estimate[:,1:]-estimate[:,:1]
                pick=picks[label]=estimate.argmax(axis=1)
                freq=np.bincount(pick,minlength=4)/REPS
                table.append(dict(source=s,i=i,t=t,k=7-t%7,d=d,method=label,
                    mse=float(np.mean((gap-delta)**2)),agreement=float(freq[mu.argmax()]),
                    change=float(1-freq[0]),regret=float(mu.max()-mu@freq),
                    reference=float(held[j]@freq-held[j,0]),wide=float(actual@freq-actual[0])))
    save_csv(folder/'resample.csv',table)
    boot=np.random.default_rng(998).integers(27,size=(10000,27))
    def ci(x):
        return dict(mean=float(x.mean()),ci95=np.quantile(x[boot].mean(1),[.025,.975]).tolist())
    result={}
    for d in (2,8,20):
        base={}
        for label in ('iid','balanced','exhaustive'):
            group=[r for r in table if r['method']==label and r['d']==d]
            assert len(group)==27
            summary={}
            for key in ('mse','agreement','change','regret','reference','wide'):
                x=np.array([v[key] for v in group])
                summary[key]=ci(x)
                if label=='iid':
                    base[key]=x
                else:
                    summary[key+'_minus_iid']=ci(x-base[key])
            result[f'{d}/{label}']=summary
            print(d,label,*[round(summary[k]['mean'],4) for k in
                          ('mse','agreement','change','regret','reference','wide')])
    (folder/'resample.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    run(**vars(p.parse_args()))
