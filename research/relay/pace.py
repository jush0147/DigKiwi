"""Post hoc pace diagnostic by complete opening. The seven windows share a path."""
import argparse
from collections import Counter
import csv
import gzip
from itertools import groupby
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np

from draw import ARMS,HERE,N,name
from evaluate import base


def describe(path):
    # Seven times 13, then 9 in the last 14, is exactly 100 in 161.
    # Faster blocks can cover shortfalls elsewhere.
    d=[path[t+21]-path[t] for t in range(0,147,21)]
    hits=[int(v>=13) for v in d]
    streak=max((sum(b) for _,b in groupby(hits)),default=0)
    return dict(blocks=d,final14=path[161]-path[147],ge13=sum(hits),streak=streak,
                ge13_pairs=sum(a*b for a,b in zip(hits,hits[1:])),
                ge13_first4=sum(hits[:4]),D100=path[100],D140=path[140],D161=path[161])


def pace(folder):
    with (HERE.parent/'flux/evidence/159.tsv').open() as f:
        flux=[0]+[int(r['cleared_after']) for r in csv.DictReader(f,delimiter='\t')]
    assert len(flux)==160 and flux[-1]==100
    out={'historical_flux':describe(flux+[100,100])}
    values={a:[] for a in ARMS}
    with ZipFile(folder/'games.zip') as z:
        for i in range(N):
            for arm in ARMS:
                *turns,end=map(json.loads,gzip.decompress(z.read(name(i,arm))).splitlines())
                d=[100-v['observation']['remaining'] for v in turns[:end['pieces']]]
                d.extend([end['cleared']]*(162-len(d)))
                values[arm].append(describe(d))
    for a,v in values.items():
        out[a]=dict(ge13_hist=Counter(x['ge13'] for x in v),
                    longest_hist=Counter(x['streak'] for x in v),
                    single=sum(x['ge13'] for x in v),adjacent=sum(x['ge13_pairs'] for x in v),
                    ge13_by_block=[sum(x['blocks'][j]>=13 for x in v) for j in range(7)],
                    highest=max(x['D161'] for x in v),
                    best=[dict(i=i,**x) for i,x in enumerate(v) if x['D161']==max(y['D161'] for y in v)])
    out['relay_minus_wide']={k:base.delta(*[np.array([x[k] for x in values[a]]) for a in ('relay','wide')])
                             for k in ('ge13','ge13_first4','ge13_pairs','streak','D100','D140','D161')}
    (folder/'pace.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    pace(**vars(p.parse_args()))
