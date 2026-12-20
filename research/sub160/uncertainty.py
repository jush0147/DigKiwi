"""Post hoc paired ROC-AUC intervals, resampling whole development games."""
import argparse
import json
from pathlib import Path

import numpy as np
from fit import audit,control,samples,fit,BETA


def interval(old,new,y,groups):
    # Compute the Mann-Whitney difference once per pair of games.
    _,idx=np.unique(groups,return_inverse=True)
    n=int(idx.max())+1
    positive=np.bincount(idx[y],minlength=n)
    negative=np.bincount(idx[~y],minlength=n)
    contrast=np.zeros((n,n))
    for score,sign in ((old,-1),(new,1)):
        neg=score[~y]
        for j in np.flatnonzero(y):
            credit=(score[j]>neg).astype(float)+.5*(score[j]==neg)
            contrast[idx[j]]+=sign*np.bincount(idx[~y],weights=credit,minlength=n)
    weights=np.random.default_rng(3159).multinomial(n,[1/n]*n,size=10000)
    denom=(weights@positive)*(weights@negative)
    mask=denom>0
    rates=((weights@contrast)*weights).sum(1)[mask]/denom[mask]
    return dict(delta=float(contrast.sum()/positive.sum()/negative.sum()),
                ci95=np.quantile(rates,[.025,.975]).tolist(),
                n_positive_games=int(sum(positive>0)),valid=int(mask.sum()))


def study(encoder,out):
    meta,x,ids=samples(control(),encoder)
    mask=meta[:,0]%5==4
    model,c=fit(meta[~mask],x[~mask])
    meta,x=meta[mask],x[mask]
    stats=audit(meta,x,model,c)
    assert stats==json.loads((out/'fit.json').read_bytes())['holdout']
    old=-x[:,0]/1000
    correction=np.trunc((np.log(model.predict(x))-c)*1000/BETA).clip(-700,700)
    new=old+np.trunc(correction/2)/1000
    joint=(meta[:,2:]>=[9,18,27]).all(axis=1)
    y={'14':meta[:,2]>=9,'28':meta[:,3]>=18,'42':meta[:,4]>=27,'joint':joint}
    results={k:interval(old,new,hit,meta[:,0]) for k,hit in y.items()}
    for k,v in results.items():
        assert abs(v['delta']-(stats[k]['new']-stats[k]['old']))<1e-10
    (out/'uncertainty.json').write_text(json.dumps(results,indent=2)+'\n')
    print(results)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('encoder',type=Path)
    p.add_argument('out',type=Path)
    study(**vars(p.parse_args()))
