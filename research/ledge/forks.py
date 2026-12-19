"""Post hoc V2 vs V0 first actions while a 161 finish had not yet been ruled out."""
import argparse
import csv
import gzip
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.append(str(HERE.parent/'reach'))
from probe import calls
from resample import worlds,describe


def comparisons(folder):
    with (folder/'routes.csv').open() as f:
        rows=[r for r in csv.DictReader(f) if r['live']=='1' and r['candidate']=='v2']
    jobs=[]
    with ZipFile(folder/'games.zip') as z:
        for r in rows:
            t=int(r['first_locked'])
            i=int(r['i'])
            a,b=[list(map(json.loads,gzip.decompress(z.read(f'{i:03}-{k}.jsonl.gz')).splitlines()))
                 for k in ['v0','v2']]
            assert a[-1]['seed']==b[-1]['seed']
            assert a[t]['observation']==b[t]['observation']
            o=a[t]['observation']
            assert o['hold'] is not None
            prefix=[u['decision']['inputs'] for u in a[:t]]
            assert prefix==[u['decision']['inputs'] for u in b[:t]]
            first=[u[t]['decision']['inputs'] for u in (a,b)]
            assert first[0]!=first[1]
            draws=worlds(o)
            for j in range(0,32,4):
                jobs.append(dict(seed=a[-1]['seed'],prefix=prefix,observed=o,actions=first,
                                 worlds=draws[j:j+4]))
    return rows,jobs


def run(folder,binary):
    rows,jobs=comparisons(folder)
    dest=folder/'forks.jsonl.gz'
    if binary:
        outputs=calls(binary,jobs,'wide')
        raw=''.join(json.dumps(s,separators=(',',':'))+'\n' for s in outputs)
        dest.write_bytes(gzip.compress(raw.encode(),mtime=0))
    outputs=list(map(json.loads,gzip.open(dest)))
    assert len(outputs)==len(jobs)
    records=[]
    for j,r in enumerate(rows):
        trials=[p for item in outputs[j*8:j*8+8] for p in item]
        assert len(trials)==32 and all(len(v)==20 and not dead for p in trials for v,dead in p)
        x=np.array([[v for v,_ in p] for p in trials])
        delta=x[:,1]-x[:,0]
        new=x[:,1,-1]>=13
        old=x[:,0,-1]>=13
        records.append(dict(i=int(r['i']),t=int(r['first_locked']),
                            **describe(delta[:,-1]),gain13=int((new & ~old).sum()),
                            loss13=int((old & ~new).sum()),mean14=float(delta[:,13].mean())))
    (folder/'forks.json').write_text(json.dumps(records,indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('--binary',type=Path)
    run(**vars(p.parse_args()))
