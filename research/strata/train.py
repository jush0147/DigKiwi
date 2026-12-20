"""Matched 20-lock objectives across four rollout depths. No prospective game data."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import gzip
import sys
from zipfile import ZipFile

import numpy as np
import sklearn
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.metrics import roc_auc_score

HERE=Path(__file__).resolve().parent
sys.path.append(str(HERE.parent/'reach'))
from fit import encode,export
DEPTHS=(2,4,8,16)
SOURCES={'convert':'wide','relay':'wide','sub160':'wide','ledge':'v2','sprint3':'wide_v2'}


def samples(binary):
    data,obs,rows=[],[],[]
    def flush():
        for r,x in zip(rows,encode(binary,obs),strict=True):
            if x is not None:
                data.append([*r,*x])
        rows.clear()
        obs.clear()
    seen=set()
    for label,arm in SOURCES.items():
        folder=HERE.parent/label/'results'
        with ZipFile(folder/'games.zip') as z:
            for i,seed in enumerate(json.loads((folder/'draw.json').read_bytes())['seeds']):
                assert seed not in seen
                seen.add(seed)
                *turns,end=map(json.loads,gzip.decompress(z.read(f'{i:03}-{arm}.jsonl.gz')).splitlines())
                assert end['seed']==seed and end['status']=='finish'
                for t in range(7,130):
                    o=turns[t]['observation']
                    if not o['hold'] or o['remaining']<=20:
                        continue
                    obs.append(o)
                    rows.append([len(seen),*[o['remaining']-turns[t+20-d]['observation']['remaining'] for d in DEPTHS]])
                if len(rows)>=4096:
                    flush()
        print(label,len(seen),flush=True)
    flush()
    for label in ('prism','scout'):
        assert seen.isdisjoint(json.loads((HERE.parent/label/'results/draw.json').read_bytes())['seeds'])
    return np.array(data,dtype='<i4')


def fit(binary,cache,folder):
    if binary:
        a=samples(binary)
        np.save(cache,a)
    else:
        a=np.load(cache)
    n=len(a)
    report=dict(sklearn=sklearn.__version__,rows=n,openings=int(np.unique(a[:,0]).size),
                features=int(a.shape[1]-5),digest=sha256(a.tobytes()).hexdigest(),validation={})
    rng=np.random.default_rng(20159)
    x=np.vstack([np.column_stack((np.full(n,d,dtype='i4'),a[:,5:])) for d in DEPTHS])
    y=a[:,1:5].T.flatten()
    center=(54*(20-x[:,0]))//100
    # Two offsets per label, one on either side of the typical requirement.
    sub=np.tile(a[:,0]%5==0,4)
    params=dict(max_iter=180,learning_rate=.09,max_leaf_nodes=14,min_samples_leaf=110,
                random_state=317,l2_regularization=6.,early_stopping=False)
    for stage in ('mean','tail'):
        if stage=='tail':
            off=np.concatenate((rng.integers(-2,1,len(x)),rng.integers(1,4,len(x))))
            req=np.clip(np.tile(center,2)+off,1,np.tile(20-x[:,0],2))
            u=np.column_stack((np.vstack((x,x)),req)).astype('i4')
            z=(np.tile(y,2)>=req).astype(int)
            test=np.tile(sub,2)
            cls=HistGradientBoostingClassifier
        else:
            u,z,test,cls=x,y-center,sub,HistGradientBoostingRegressor
        for final in (False,True):
            model=cls(**params)
            if final:
                model.fit(u,z)
                export(model,1,0,folder/(stage+'.txt'))
                break
            model.fit(u[~test],z[~test])
            for d in DEPTHS:
                m=sub&(x[:,0]==d)
                if stage=='mean':
                    err=model.predict(x[m])-z[m]
                    metrics=dict(mse=float(np.mean(err*err)),constant=float(np.var(z[m])))
                else:
                    target=int(0.54*(20-d))+1
                    pred=model.predict_proba(np.column_stack((x[m],np.full(int(m.sum()),target))))[:,1]
                    metrics=dict(target=target,auc=float(roc_auc_score(y[m]>=target,pred)))
                report['validation'][f'{stage}_{d}']=metrics
            print(stage,report,flush=True)
    for stage in ['mean','tail']:
        report[stage]=sha256((folder/(stage+'.txt')).read_bytes()).hexdigest()
    (folder/'fit.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('cache',type=Path)
    p.add_argument('--binary',type=Path)
    fit(**vars(p.parse_args()))
