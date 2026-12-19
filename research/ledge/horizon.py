"""Follow the same synthetic forks to 161. Only the host sees the replacement streams."""
import argparse
import gzip
import json
from pathlib import Path
import sys

import numpy as np

from forks import HERE, comparisons, calls, describe
sys.path.append(str(HERE.parent/'cpu_slack'))
from gate import impossible, low


def replay(folder,binary):
    rows,jobs=comparisons(folder)
    dest=folder/'horizon.jsonl.gz'
    if binary:
        outputs=calls(binary,jobs,'wide','--through-161')
        raw=''.join(json.dumps(s,separators=(',',':'))+'\n' for s in outputs)
        dest.write_bytes(gzip.compress(raw.encode(),mtime=0))
    return rows,jobs


def summarize(folder,rows,jobs):
    from zipfile import ZipFile
    short=list(map(json.loads,gzip.open(folder/'forks.jsonl.gz')))
    long=list(map(json.loads,gzip.open(folder/'horizon.jsonl.gz')))
    assert len(long)==len(short)==len(jobs)==8*len(rows)
    results=[]
    for k,r in enumerate(rows):
        i=int(r['i'])
        t=int(r['first_locked'])
        with ZipFile(folder/'games.zip') as z:
            trace=gzip.decompress(z.read(f'{i:03}-v2.jsonl.gz'))
            prefix=list(map(json.loads,trace.splitlines()))[:t+1]
        assert all(low(m['observation']) for m in prefix)
        start=100-prefix[-1]['observation']['remaining']
        outcomes=[]
        for j in range(k*8,k*8+8):
            assert jobs[j]['observed']==prefix[-1]['observation']
            assert len(long[j])==len(short[j])==4
            for trial,control in zip(long[j],short[j],strict=True):
                pair=[]
                for (path,dead,history),(first20,early_dead) in zip(trial,control,strict=True):
                    assert not dead and not early_dead and path[:20]==first20
                    assert path==sorted(path) and len(history)==len(path)-1
                    assert len(path)==161-t or path[-1]+start==100
                    gate=161
                    safe=True
                    for n,(o,upper) in enumerate(history,1):
                        assert o['locked']==t+n and o['remaining']==100-start-path[n-1]
                        safe &= low(o)
                        if gate==161 and (upper<o['remaining'] or (safe and impossible(o,upper))):
                            gate=t+n
                    assert path[-1]+start<100 or gate==161
                    pair.append((start+path[19],gate,start+path[-1]))
                outcomes.append(pair)
        assert len(outcomes)==32
        x=np.array(outcomes)
        d=x[:,1]-x[:,0]
        counts={}
        for threshold in [90,95,100]:
            a,b=x[:,:,2].T>=threshold
            counts[threshold]=dict(v0=int(a.sum()),v2=int(b.sum()),
                                   gained=int((b&~a).sum()),lost=int((a&~b).sum()))
        results.append(dict(i=i,locked=t,dug=start,v0=x[:,0].mean(0).tolist(),
                            v2=x[:,1].mean(0).tolist(),after20=describe(d[:,0]),
                            gate=describe(d[:,1]),after161=describe(d[:,2]),counts=counts,
                            tie20_then_change=int(((d[:,0]==0)&(d[:,2]!=0)).sum()),
                            sign_flip=int((d[:,0]*d[:,2]<0).sum())))
    assert [r['after20']['mean'] for r in results]==[r['mean'] for r in json.loads((folder/'forks.json').read_bytes())]
    (folder/'horizon.json').write_text(json.dumps(results,indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('--binary',type=Path)
    args=p.parse_args()
    summarize(args.folder,*replay(**vars(args)))
