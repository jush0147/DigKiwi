"""Exploratory distribution shape, without conditioning on a policy's successes."""
import csv
import json
from pathlib import Path
import sys

import numpy as np

from draw import ARMS,N


def scan(folder):
    with (folder/'paired.csv').open() as f:
        rows={(r['arm'],int(r['i'])):r for r in csv.DictReader(f)}
    def field(a,k):
        return np.array([int(rows[a,i][k]) for i in range(N)])
    def parts(d):
        x=np.sort(d,axis=-1)
        lo=x[...,:10].mean(-1)
        hi=x[...,-10:].mean(-1)
        center=x[...,10:-10].mean(-1)
        return dict(bottom10=lo,middle76=center,top10=hi,spread=hi-center,
                    **{f'ge{k}':(d>=k).mean(-1) for k in range(80,101)})
    rng=np.random.default_rng(316)
    rep=rng.integers(0,N,(10000,N))
    a,b=[field(k,'digs') for k in ARMS]
    xa,xb=parts(a),parts(b)
    ra,rb=parts(a[rep]),parts(b[rep])
    stats={k:dict(wide=float(xa[k]),convert=float(xb[k]),
                  delta=float(xb[k]-xa[k]),ci95=np.quantile(rb[k]-ra[k],[.025,.975]).tolist())
           for k in xa}
    for arm in ARMS:
        i=field(arm,'penalty').argmin()
        stats[arm]=dict(best=rows[arm,i],latest_gate=int(field(arm,'gate').max()))
    with (folder/'selected.csv').open() as f:
        chosen=list(csv.DictReader(f))
    early=np.array([int(r['convert'])-int(r['wide']) for r in chosen])
    late=np.array([int(rows['convert',int(r['i'])]['ge90'])-int(rows['wide',int(r['i'])]['ge90']) for r in chosen])
    stats['early_vs_late']={str(j):{str(k):int(sum((np.sign(early)==j)&(late==k)))
                                  for k in (-1,0,1)} for j in (-1,0,1)}
    (folder/'distribution.json').write_text(json.dumps(stats,indent=2)+'\n')


if __name__=='__main__':
    scan(Path(sys.argv[1]))
