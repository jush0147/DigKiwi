"""A small symmetric ridge fit. Targets use complete games, never in-game hidden state."""
import gzip
import json
from statistics import mean
import subprocess

import numpy as np
from collect import DATA, cross, validate

NAMES=['landing','dug','immediate_rank','visible_best','visible_top8','sample_mean']
THRESHOLD=0.1


def margins(worlds):
    # C action minus S action, first with S, then with C as continuation.
    return [mean(len(w['C'+rest]['turns'])-len(w['S'+rest]['turns']) for w in worlds)
            for rest in ('S','C')]


def target(ds):
    if ds[0]*ds[1]<=0:
        return None
    return min(2.,abs(ds[0]),abs(ds[1]))*(1 if ds[0]>0 else -1)


def records():
    for old in (True,False):
        files=sorted((cross.DATA if old else DATA).glob('batch*.jsonl.gz' if old else 'dev*.jsonl.gz'))
        for path in files:
            with gzip.open(path) as f:
                for line in f:
                    row=json.loads(line)
                    (cross.validate if old else validate)(row)
                    g=row['game']
                    if not g['worlds']:
                        yield dict(seed=row['request']['seed'],old=old,split=False)
                        continue
                    s,c=(g['decisions'][j] for j in g['proposals'][-1])
                    ws=g['worlds']
                    d=margins(ws)
                    yield dict(seed=row['request']['seed'],old=old,split=True,
                               pair=dict(obs=s['before'],moves=[s['placement'],c['placement']]),
                               first=margins(ws[:2]),second=margins(ws[2:]),full=d,y=target(d))


def features(pairs):
    raw=subprocess.check_output([cross.ROOT/'target/release/examples/full_cheese','--projection'],
                                cwd=cross.ROOT,input=json.dumps(dict(feature_pairs=pairs)),
                                text=True,timeout=240)
    return list(map(json.loads,raw.splitlines()))


def fit(X,y):
    rms=np.maximum(np.sqrt(np.mean(X**2,axis=0)),1e-9)
    z=X/rms
    return np.linalg.solve(z.T@z+len(X)*0.5*np.eye(X.shape[1]),z.T@y)/rms


def train(rows):
    data=[r for r in rows if r['split'] and r['y'] is not None]
    assert len(data)>2
    X=np.array([r['diff'] for r in data])
    y=np.array([r['y'] for r in data])
    w=fit(X,y)
    loo=[]
    for j in range(len(data)):
        keep=np.arange(len(data))!=j
        loo.append(float(X[j]@fit(X[keep],y[keep])))
    def diagnostics(pred):
        return dict(correct=int(np.sum(pred*y>0)),replace=int(np.sum(pred<=-THRESHOLD)),
                    switched_correct=int(np.sum((pred<=-THRESHOLD)&(y<0))),
                    mae=float(np.mean(abs(pred-y))))
    return dict(names=NAMES,weights=w.tolist(),threshold=THRESHOLD,n=len(data),
                prefer_C=int(np.sum(y<0)),prefer_S=int(np.sum(y>0)),train=diagnostics(X@w),
                loo=diagnostics(np.array(loo)),loo_by_seed={r['seed']:v for r,v in zip(data,loo)})


def label_check(rows,old):
    group=[r for r in rows if r['old']==old]
    sign=[]
    for r in group:
        if not r['split']:continue
        y=target(r['first'])
        if y is not None:
            ds=[x*(-1 if y<0 else 1) for x in r['second']]
            sign.append(dict(seed=r['seed'],second_advantage=ds))
    return dict(total=len(group),split=sum(r['split'] for r in group),
                four_draw_labels=sum(r.get('y') is not None for r in group),
                first_agree=len(sign),repeated=sum(min(x['second_advantage'])>0 for x in sign),
                second_negative=sum(min(x['second_advantage'])<0 for x in sign),details=sign)


def main():
    rows=sorted(records(),key=lambda r:r['seed'])
    assert len(set(r['seed'] for r in rows))==len(rows)
    dev=[r for r in rows if not r['old']]
    assert [r['seed'] for r in dev]==list(range(14817001001,14817001001+len(dev)))
    split=[r for r in rows if r['split']]
    readings=features([r['pair'] for r in split])
    for r,(a,b) in zip(split,readings,strict=True):
        r['features']=[a,b]
        r['diff']=[y-x for x,y in zip(a['x'],b['x'])]
    model=train(rows)
    stats={group:label_check(rows,group=='old') for group in ('old','new')}
    for name,obj in [('fit',model),('labels',stats),('train',rows)]:
        (DATA/f'{name}.json').write_text(json.dumps(obj,indent=2)+'\n')
    print(stats)
    print(model)


if __name__=='__main__':
    main()
