"""Separate maximizing over sample noise from model and continuation error."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path

import numpy as np
from panel import ARMS,lines
from study import BUDGETS,DEPTHS,cube,examples,U,save_csv


def interval(x,idx):
    return dict(value=float(x.mean()),ci95=np.quantile(x[idx].mean(axis=1),[.025,.975]).tolist())


def derive(folder):
    rows=[r for s in ARMS for r in examples(folder,s)[0]]
    n=len(rows)
    i=np.arange(n)
    idx=np.random.default_rng(604).integers(n,size=(10000,n))
    truth=cube(rows,20)[0].mean(axis=1)@U/1000
    actual=np.array([[r['wide'],*[x['digs'] for x in r['results']]] for r in rows])
    wide=actual+2*(actual>=12)+4*(actual>=13)
    def effect(v,pick):
        return v[i,pick]-v[:,0]
    gap=np.array([[c[1] for c in r['log'][:4]] for r in rows])
    results,tab={},[]
    for d in DEPTHS:
        v,cost=cube(rows,d)
        score=v@U/1000
        for budget in BUDGETS:
            for k in (2,3,4):
                if budget%(k*d):
                    continue
                m=budget//(k*d)
                first=score[:,:m,:k].mean(axis=1)
                p=first.argmax(axis=1)
                est=effect(first,p)
                ref=effect(truth,p)
                obs=effect(wide,p)
                stats=dict(pred=est,reference=ref,wide=obs,digs=effect(actual,p),
                           ge12=effect((actual>=12).astype(int),p),ge13=effect((actual>=13).astype(int),p))
                if 2*m<=score.shape[1]:
                    second=score[:,m:2*m,:k].mean(axis=1)
                    check=effect(second,p)
                    stats.update(independent=check,selection=est-check,model=check-ref,
                                 same=(second.argmax(axis=1)==p).astype(float))
                key=f'{k}x{d}x{m}'
                totals=cost[:,:m,:k].sum(axis=(1,2))
                results[key]=dict(budget=budget,n=n,changes=int((p>0).sum()),
                                  **{name:interval(x,idx) for name,x in stats.items()})
                tab.append(dict(budget=budget,k=k,d=d,m=m,changes=int((p>0).sum()),
                       nodes=float(totals[:,0].mean()),ms=float(totals[:,1].mean()/1e6),
                       **{name:float(x.mean()) if (x:=stats.get(name)) is not None else None
                          for name in ('pred','independent','selection','model','same','reference','wide','digs','ge12','ge13')}))
    save_csv(folder/'allocations.csv',tab)

    stages={}
    plans=np.array([alloc for _,_,alloc in lines(folder/'bag.jsonl.gz')])
    assert plans.shape==(n,8)
    spent,j,first,check,deep,best,cut,choice=plans.T
    assert np.all(cut==20+gap[i,j]//4)
    a=first>8*cut
    b=a&(check>32*cut)
    assert np.array_equal(spent,64+128*a+576*b)
    assert (choice[~b]==0).all()
    for label,p in [('nominate',j*a),('strata',j*b),('strataxl',choice)]:
        stages[label]=dict(selected=int((p>0).sum()),
            reference=interval(effect(truth,p),idx),wide=interval(effect(wide,p),idx),
            digs=interval(effect(actual,p),idx),mean_units=float(np.mean(
                np.full_like(spent,64) if label=='nominate' else np.minimum(spent,192) if label=='strata' else spent)))
    # Compare independent confirmation on the same proposed pair, before each veto.
    report=dict(n=n,plans=results,stages=stages,usage=dict(Counter(map(int,spent))),
        nominated=dict(first=float(first[a].mean()/8000),second=float(check[a].mean()/32000)),
        confirmed=dict(second=float(check[b].mean()/32000),deep=float(deep[b].mean()/36000)))
    (folder/'transfer.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    for key in ('2x2x48','2x4x24','2x8x12','2x16x6','3x8x8','4x2x24','4x4x12','4x8x6','4x16x3','4x8x24','4x16x12'):
        r=results[key]
        print(key,r['changes'],*[round(r[f]['value'],4) for f in
                    ('pred','independent','selection','reference','wide','same')])
    print(report['usage'],report['nominated'],report['confirmed'])


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    derive(p.parse_args().folder)
