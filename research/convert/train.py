"""Hindsight targets on old, independent openings. Recompute ALL features with V2."""
import argparse
from hashlib import sha256
import gzip
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.metrics import roc_auc_score, brier_score_loss

HERE=Path(__file__).resolve().parent
sys.path.append(str(HERE.parent/'reach'))
from fit import export,encode


def extract(binary,label,folder):
    # Same thinning as Reach. A host failure earns its terminal progress.
    selected=[]
    batch=[]
    def flush():
        features=encode(binary,[o for o,_ in batch])
        for (_,row),f in zip(batch,features,strict=True):
            if f is not None:
                selected.append([*row,*f])
        batch.clear()
    seen=set()
    with ZipFile(HERE.parent/label/'results/games.zip') as z:
        for name in sorted(z.namelist()):
            if not name[0].isdigit():
                continue
            *turns,end=map(json.loads,gzip.decompress(z.read(name)).splitlines())
            seen.add(end['seed'])
            i=int(name[:3])
            for t in range(6+i%2,min(137,len(turns)),2):
                o=turns[t]['observation']
                if o['remaining']<=19 or o['hold'] is None:
                    continue
                last=turns[t+19]['observation']['remaining'] if t+19<len(turns) else 100-end['cleared']
                family=1 if end['strategy']=='flux' else 0 if end['strategy']=='wide' else 2
                batch.append((o,(i,o['remaining']-last,family)))
                if len(batch)==4096:
                    flush()
    if batch:
        flush()
    data=np.asarray(selected,dtype='<i4')
    np.save(folder/(label+'.npy'),data)
    assert len(seen)==180
    return data,seen


def fit(binary,folder,out):
    out.mkdir(parents=True,exist_ok=True)
    folder.mkdir(parents=True,exist_ok=True)
    stats={}
    old=set(json.loads((HERE.parent/'tail_value/results/draw.json').read_bytes())['seeds'])
    parts=[]
    for name in ['pivotal','cpu_slack']:
        p,seen=extract(binary,name,folder)
        assert old.isdisjoint(seen)
        old |= seen
        parts.append(p)
        stats[name]=dict(rows=len(p),sha256=sha256(p.tobytes()).hexdigest())
        print(name,stats[name],flush=True)
    data=np.vstack(parts)
    holdout=data[:,0]%5==4
    params=dict(learning_rate=.085,max_iter=180,max_leaf_nodes=17,min_samples_leaf=130,
                l2_regularization=10.,random_state=381,early_stopping=False)
    # One discrete survival curve. A dig on the proposed first lock reduces
    # the required threshold by one. Stratify controllers and pool sparse leaves.
    x=data[:,2:]
    y=data[:,1]
    stats['development']={}
    for mode in ['mean','curve']:
        for final in (False,True):
            use=~holdout if not final else np.ones(len(x),dtype=bool)
            if mode=='curve':
                a=np.concatenate([np.column_stack((x[use],np.full(use.sum(),k))) for k in (11,12,13)])
                b=np.concatenate([y[use]>=k for k in (11,12,13)])
                m=HistGradientBoostingClassifier(**params).fit(a,b)
            else:
                m=HistGradientBoostingRegressor(**params).fit(x[use],y[use])
            if final:
                export(m,1,0,out/(mode+'.txt'))
                continue
            for k in (11,12,13):
                truth=y[holdout]>=k
                a=np.column_stack((x[holdout],np.full(holdout.sum(),k)))
                pred=m.predict_proba(a)[:,1] if mode=='curve' else m.predict(x[holdout])
                stats['development'][f'{mode}{k}']=dict(n=len(pred),hits=int(truth.sum()),
                    auc=float(roc_auc_score(truth,pred)),
                    brier=float(brier_score_loss(truth,pred)) if mode=='curve' else None)
            print(mode,stats['development'],flush=True)
    (out/'training.json').write_text(json.dumps(stats,indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['binary','folder','out']:
        p.add_argument(name,type=Path)
    fit(**vars(p.parse_args()))
