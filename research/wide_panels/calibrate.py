"""Keep the pilot observations, not the provisional pass/fail labels."""
import gzip
import json
from pathlib import Path
import resource
import subprocess
import sys
import time

import numpy as np

from panels import HERE, SIZE, save, sha, shard

PERCENTILES=[0,10,25,50,75,85,90,95,98,99,100]


def pilot(root,exe):
    meta=json.loads((HERE/'panels.json').read_bytes())
    for p in 'AB':
        data=shard(meta[p],p,0)
        tic=time.time()
        before=resource.getrusage(resource.RUSAGE_CHILDREN)
        raw=subprocess.check_output([exe,'pilot'],input=data)
        after=resource.getrusage(resource.RUSAGE_CHILDREN)
        save(root/(p+'.pilot'),raw)
        save(root/(p+'.clock'),dict(cpu_s=after.ru_utime-before.ru_utime+after.ru_stime-before.ru_stime,
                                   wall_s=time.time()-tic))


def summary(root):
    meta=json.loads((HERE/'panels.json').read_bytes())
    data=[]
    out={'percentiles':PERCENTILES}
    for p in 'AB':
        raw=(root/(p+'.pilot')).read_bytes()
        rows=json.loads(raw[SIZE:])
        for r in rows:
            del r['stage']
            assert r['locks']==16 and r['a']>=234
        data.extend(rows)
        out[p]=dict(n=SIZE,sha256=meta[p]['shards'][0],selected=len(rows),
                    **json.loads((root/(p+'.clock')).read_bytes()))
        save(root/'check'/(p+'.pilot.json.gz'),gzip.compress(json.dumps(rows,sort_keys=True).encode(),mtime=0))
    def quant(values):
        return [int(x) for x in np.percentile(values,PERCENTILES)]
    out['pilot_n']=len(data)
    out['pilot']={k:dict(d=quant([v['marks'][j][1] for v in data]),
                         s=quant([v['marks'][j][2] for v in data])) for j,k in enumerate([9,16])}
    save(root/'check/calibration.json',out)


if __name__=='__main__':
    root=Path(sys.argv[1])
    if len(sys.argv)>2:
        pilot(root,sys.argv[2])
    summary(root)
