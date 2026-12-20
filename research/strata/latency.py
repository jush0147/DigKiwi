"""Serial retest of all observed >250 ms decisions preceding Bound 159."""
import argparse
import csv
import gzip
import json
from pathlib import Path
from zipfile import ZipFile
import numpy as np
from draw import ARMS,N,name
from speed import measure,stats


def latency(folder,binary):
    with (folder/'paired.csv').open() as f:
        bound={(r['arm'],int(r['i'])):int(r['bound159']) for r in csv.DictReader(f)}
    results={}
    with ZipFile(folder/'games.zip') as z:
        for a in ARMS:
            selected=[]
            for i in range(N):
                blob=gzip.decompress(z.read(name(i,a))).splitlines()[:bound[a,i]]
                selected.extend((i,t) for t in map(json.loads,blob) if t['wall_us']>250000)
            if not selected:
                results[a]=dict(n=0,samples=[])
                continue
            times,diff=measure(binary,a,[t for _,t in selected])
            assert not diff
            results[a]=dict(n=len(times),serial=stats(np.array(times)),
                samples=[dict(i=i,t=t['observation']['locked'],parallel_ms=t['wall_us']/1000,serial_ms=ms)
                         for (i,t),ms in zip(selected,times,strict=True)])
            print(a,results[a]['serial'],flush=True)
    (folder/'latency.json').write_text(json.dumps(results,indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('binary',type=Path)
    latency(**vars(p.parse_args()))
