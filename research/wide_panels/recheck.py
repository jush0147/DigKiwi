"""Additional confirmation via observation-only decisions in reverse order."""
from pathlib import Path
import sys
import time
import csv
import json

from games import cpu,load
from panels import HERE,save,sha
from preflight import decide,projection
import replay


def test(root,report,exe):
    data=[]
    with (report/'games.csv').open() as f:
        rows=list(csv.DictReader(f))
    for p in 'AB':
        group=[r for r in rows if r['panel']==p]
        best=min(int(r['pieces']) for r in group)
        best_pass=min((int(r['pieces']) for r in group if r['selection']=='pass'),default=None)
        for r in group:
            k=int(r['pieces'])
            if k>min(175,max(167,best)) and k!=best and not (k==best_pass and r['selection']=='pass'):
                continue
            start,before=time.time(),cpu()
            name=p+r['index']+'.jsonl.gz'
            blob=(root/r['archive']/name).read_bytes()
            assert sha(blob)==r['sha256']
            records=replay.decode(blob)
            replay.check(records)
            moves=projection(records)
            decide(exe,moves)
            data.append(dict(panel=p,seed=r['seed'],pieces=k,route=r['route'],
                             projection=sha(json.dumps(moves,sort_keys=True).encode()),
                             start=start,end=time.time(),cpu_s=cpu()-before))
            print(p,k,r['seed'],flush=True)
    save(report/'reverse.json',dict(binary=sha(exe.read_bytes()),results=data))


if __name__=='__main__':
    assert __debug__
    test(Path(sys.argv[1]),Path(sys.argv[2]),Path(sys.argv[3]))
