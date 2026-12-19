"""Single-stream offline RPC cost and strict observation checks for all three builds."""
import argparse
import gzip
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

import numpy as np
from draw import HERE,ARMS,name
from reach.cadence import calibration
sys.path.append(str(HERE.parent/'cpu_slack'))
from calibrate import replay,quant


def verify(folder,arm,binary):
    with ZipFile(folder/'games.zip') as z:
        blob=z.read(name(0,arm))
    moves=list(map(json.loads,gzip.decompress(blob).splitlines()))[:-1]
    o=moves[0]['observation']
    bad=[dict(o,next=o['next']+['S']),dict(o,next=o['next'][:-1]),
         dict(o,seed='1'),dict(o,deadline=[]),dict(o,spawned=9)]
    order=[87,0,160,86,1,87,0]
    queries=bad+[moves[i]['observation'] for i in order]
    payload=''.join(json.dumps(q)+'\n' for q in queries)
    got=list(map(json.loads,subprocess.check_output([binary,'--strategy','wide'],
                                                   input=payload,text=True).splitlines()))
    assert [r['action'] for r in got[:5]]==['error']*5
    assert got[5:]==[moves[i]['decision'] for i in order]


def run(folder,binaries):
    calibration(HERE.parent/'reach/results')
    reference=json.loads((HERE.parent/'reach/challenge-benchmark.json').read_bytes())
    win=np.array(reference['latency_ms']['wide']['raw'])
    rpc=dict(zip(ARMS,binaries,strict=True))
    raw={a:[] for a in ARMS}
    for arm,b in rpc.items():
        verify(folder,arm,b)
    for arm in [*ARMS,*reversed(ARMS)]:
        raw[arm].append(replay(rpc[arm],'wide','flux-2pps'))
    def ranks(v):
        return [float(quant(v,p)) for p in (.5,.95,.99,1)]
    m={a:np.mean(raw[a],axis=0) for a in ARMS}
    result=dict(sha256={a:sha256(b.read_bytes()).hexdigest() for a,b in rpc.items()},
                rejected=5,matched=7,n=len(win),linux={a:ranks(v) for a,v in m.items()},
                windows_estimate={a:ranks(win*v/m['v0']) for a,v in m.items()},raw=raw)
    (folder/'latency.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('binaries',nargs=3,type=Path)
    run(**vars(p.parse_args()))
