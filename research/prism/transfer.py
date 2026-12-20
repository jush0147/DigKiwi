"""Exploratory transfer diagnostic. Select using replacement futures and evaluate on the original."""
import argparse
import csv
import json
from pathlib import Path
import numpy as np

from noise import indexed,weights,interval,OLD


def transfer(ids,a,b):
    # First column is the withheld game future. The remaining columns are
    # paired simulated outcomes. No grid row is itself an evaluation unit.
    w=weights(ids)
    w/=w.sum(axis=1,keepdims=True)
    d=b-a
    ge12=(b>=12).astype(int)-(a>=12)
    ge13=(b>=13).astype(int)-(a>=13)
    y=d[:,0]
    def assess(s):
        return dict(selected=int(s.sum()),won=int((y[s]>0).sum()),lost=int((y[s]<0).sum()),
                    estimated_total=float(d[s,1:].mean(axis=1).sum()),actual_total=int(y[s].sum()),
                    ge12=int(ge12[s,0].sum()),ge13=int(ge13[s,0].sum()),
                    actual_per_offer=interval(w@(y*s)),vs_all=interval(w@(y*s-y)))
    return dict(n=len(ids),worlds=d.shape[1]-1,all=assess(np.ones(len(y),bool)),
                favorable_grid=assess(d[:,1:].sum(axis=1)>0),positive_original_oracle=assess(y>0))


def run(folder,dev):
    prior=indexed(OLD/'repeatability.csv')
    def series(cols):
        return np.array([[int(r[c]) for c in cols] for r in prior.values()])
    old=transfer([k[0] for k in prior],series(['wide','base1','base2']),series(['alternative','alt1','alt2']))
    (dev/'transfer.json').write_text(json.dumps(old,indent=2)+'\n')
    if folder is None:
        return
    results={}
    with (folder/'grid.csv').open() as f:
        grid=list(csv.DictReader(f))
    for arm in ('scout','prism'):
        with (folder/f'{arm}-interventions.csv').open() as f:
            original=list(csv.DictReader(f))
        ids=[int(r['i']) for r in original]
        cells=[r for r in grid if r['arm']==arm]
        assert [int(v['i']) for v in cells]==[i for i in ids for _ in range(4)]
        def panel(field):
            return np.column_stack(([int(r[field+'20']) for r in original],
                  np.array([int(r[field]) for r in cells]).reshape(-1,4)))
        results[arm]=transfer(ids,panel('wide'),panel('single'))
    (folder/'transfer.json').write_text(json.dumps(results,indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('dev',type=Path)
    p.add_argument('--folder',type=Path)
    run(**vars(p.parse_args()))
