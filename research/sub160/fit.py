"""Fit once on unfiltered Wide routes. Panel archives enter only the diagnostic pass."""
import argparse
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import roc_auc_score

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from reach.fit import export

PANEL='1e1ec6bae82e35f8843e64e802febe4a801a1ef6:research/wide_panels/results/'
SOURCE={'complete.zip':'965d01d1bb5ca2721a9061fdac2f1ea06d6413b9e73dbfa5291a57f428edda71',
        'saved.zip':'ccc33a30b7eb527a09935aa78c41c1ac675ad795cc61509d0414fc376d67de5f',
        'games.csv':'aaa11f3e796c258b65cee79aad4bdf5a58dccb739fc16096abd252f55356feeb'}
BETA=np.log(2)/np.sqrt(2)


def source(name):
    data=subprocess.check_output(['git','show',PANEL+name])
    assert hashlib.sha256(data).hexdigest()==SOURCE[name]
    return data


def control():
    for study,arm,n in [('ledge','v2',60),('convert','wide',96),('relay','wide',96)]:
        with ZipFile(ROOT.parent/study/'results/games.zip') as z:
            for i in range(n):
                yield z.read(f'{i:03}-{arm}.jsonl.gz')


def panel():
    known={r['seed']:r for r in csv.DictReader(io.StringIO(source('games.csv').decode()))}
    assert len(known)==870
    for name in ('complete.zip','saved.zip'):
        with ZipFile(io.BytesIO(source(name))) as z:
            for k in sorted(z.namelist()):
                if k.endswith('.jsonl.gz'):
                    raw=z.read(k)
                    end=json.loads(gzip.decompress(raw).splitlines()[-1])
                    r=known.pop(end['seed'])
                    assert int(r['pieces'])==end['pieces'] and end['status']=='finish'
                    yield raw
    assert not known


def samples(stream,encoder):
    features,targets,ids=[],[],[]
    for blob in stream:
        *moves,end=map(json.loads,gzip.decompress(blob).splitlines())
        assert end['source']=='reject' and end['strategy'] in ('wide','wide_v2')
        ids.append(end['seed'])
        for t in range(7,118):
            o=moves[t]['observation']
            g=o['garbage_rows']
            if g<6 or any(o['rows'][g+6:]) or moves[t-6]['observation']['hold'] is None:
                continue
            # Residual before this current piece. Six locks ago the public
            # preview ended exactly one draw before it, since Hold was filled.
            mask=moves[t-6]['mask']
            hand='IOTSZJL'.index(o['hold'])
            assert mask & (1<<'IOTSZJL'.index(o['current']))
            cap=sum(r<<(10*j) for j,r in enumerate(o['rows'][g:g+6]))
            holes=[1023^o['rows'][g-1-j] for j in range(6)]
            features.append((cap,hand,mask,holes))
            d=[o['remaining']-moves[t+k]['observation']['remaining'] for k in (14,28,42)]
            targets.append([len(ids)-1,t,*d])
    assert len(ids)==len(set(ids))
    encoded=[]
    for j in range(0,len(features),4096):
        batch=features[j:j+4096]
        inp=''.join(json.dumps(v)+'\n' for v in batch)
        out=subprocess.check_output([encoder,'encode'],input=inp,text=True)
        encoded.extend(map(json.loads,out.splitlines()))
    assert len(targets)==len(encoded)
    return np.array(targets,dtype='<i4'),np.array(encoded,dtype='<i4'),ids


def utility(meta):
    # Shortfalls relative to approximately 100/159 pace. Normalize by
    # sqrt(duration), then let the weakest checkpoint set the reward.
    margins=(meta[:,2:]-[9,18,27])/np.sqrt([1,2,3])
    return np.exp2(margins.min(axis=1))


def exposure(x):
    return np.exp(-BETA*x[:,0].clip(-4000,7000)/1000)


def fit(meta,x):
    # Poisson with an offset log(exposure), expressed as weighted ratios.
    prior=exposure(x)
    model=HistGradientBoostingRegressor(loss='poisson',max_iter=150,max_leaf_nodes=6,
        learning_rate=.04,max_depth=3,min_samples_leaf=120,l2_regularization=4,
        early_stopping=False,random_state=159)
    model.fit(x,utility(meta)/prior,sample_weight=prior)
    center=np.log(np.mean(utility(meta))/np.mean(prior))
    return model,center


def audit(meta,x,model,center):
    old=-x[:,0]/1000
    excess=(np.log(model.predict(x))-center)/BETA
    delta=np.trunc(excess*1000).clip(-700,700)
    new=old+np.trunc(delta/2)/1000
    summary=dict(games=len(set(meta[:,0])),rows=len(meta),
                 digest=hashlib.sha256(meta.tobytes()+x.tobytes()).hexdigest())
    for j,threshold in enumerate([9,18,27]):
        y=meta[:,2+j]>=threshold
        summary[str(14*(1+j))]=dict(hits=int(y.sum()),old=float(roc_auc_score(y,old)),
                                    new=float(roc_auc_score(y,new)))
    y=(meta[:,2:]>=[9,18,27]).all(axis=1)
    summary['joint']=dict(hits=int(y.sum()),old=float(roc_auc_score(y,old)),new=float(roc_auc_score(y,new)))
    return summary


def run(encoder,out,diagnose):
    out.mkdir(exist_ok=True,parents=True)
    meta,x,ids=samples(control(),encoder)
    assert len(ids)==252
    test=meta[:,0]%5==4
    m,c=fit(meta[~test],x[~test])
    report=dict(holdout=audit(meta[test],x[test],m,c),n=len(meta),
                digest=hashlib.sha256(meta.tobytes()+x.tobytes()).hexdigest())
    m,c=fit(meta,x)
    export(m,1/BETA,-c/BETA,out/'carry.txt')
    report['model']=hashlib.sha256((out/'carry.txt').read_bytes()).hexdigest()
    (out/'fit.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report,flush=True)
    if diagnose:
        other,z,extra=samples(panel(),encoder)
        assert set(ids).isdisjoint(extra)
        stats=audit(other,z,m,c)
        (out/'stress.json').write_text(json.dumps(stats,indent=2)+'\n')
        print(stats)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('encoder',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--diagnose',action='store_true')
    run(**vars(p.parse_args()))
