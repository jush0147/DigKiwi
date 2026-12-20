"""Exploratory test of training labels using opposite corners for independent evaluation."""
import argparse
import json
from pathlib import Path
import numpy as np

from crossed import ARMS,decompose,weights,interval
from paired import lines


def run(folder):
    raw=lines(folder/'grid.jsonl.gz')
    out={}
    for arm in ARMS:
        trials=[r for r in raw if r['id'][1]==arm]
        ids=[r['id'][0] for r in trials]
        assert len(set(ids))==len(ids)
        w=weights(ids)/len(ids)
        diff=np.array([[[y[1]-x[1] for x,y in zip(a,b,strict=True)] for a,b in r['history']]
                       for r in trials])
        assert diff.shape==(len(ids),4,20)
        y=diff[:,:,19]
        out[arm]={}
        for h in (1,3,5,7,10,14,17,20):
            x=diff[:,:,h-1]
            m=decompose(w,x)
            # Each indicator is applied to the same set of four targets.
            # The permutation changes which hidden streams the label shares.
            take=x>0
            means={}
            for k,flip in enumerate(('same','other_holes','other_pieces','independent')):
                means[flip]=w@(take*y[:,np.arange(4)^k]).mean(axis=1)
            means['selection_gap']=means['same']-means['independent']
            means['independent_minus_always']=means['independent']-w@y.mean(axis=1)
            out[arm][h]=dict(selected=int(take.sum()),cells=int(take.size),
                  repeatability=m['repeatability'],within=m['within'],between=m['between'],
                  **{k:interval(v) for k,v in means.items()})
    (folder/'horizon.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    run(**vars(p.parse_args()))
