"""Replay public requests serially. Project the Windows trace by matched Linux ratios."""
import argparse
import gzip
import hashlib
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


def verify(folder,binary):
    with ZipFile(folder/'games.zip') as z:
        ref={}
        for a in ARMS:
            *moves,end=map(json.loads,gzip.decompress(z.read(name(0,a))).splitlines())
            ref[a]=moves
    o=ref['wide'][0]['observation']
    bad=[dict(o,next=o['next']+['S']),dict(o,next=o['next'][:-1]),
         dict(o,seed='1'),dict(o,deadline=[]),dict(o,spawned=9)]
    for a in ARMS:
        moves=ref[a]
        order=[87,0,160,86,1,87,0]
        if a=='convert':
            order.extend(i for i,(x,y) in enumerate(zip(ref['wide'],moves))
                         if x['observation']==y['observation'] and x['decision']!=y['decision'])
        queries=bad+[moves[i]['observation'] for i in order]
        payload=''.join(json.dumps(q)+'\n' for q in queries)
        got=list(map(json.loads,subprocess.check_output([binary,'--strategy',a],input=payload,text=True).splitlines()))
        assert [r['action'] for r in got[:5]]==['error']*5
        assert got[5:]==[moves[i]['decision'] for i in order]


def timing(folder,binary):
    verify(folder,binary)
    calibration(HERE.parent/'reach/results')
    ref=json.loads((HERE.parent/'reach/challenge-benchmark.json').read_bytes())
    win=np.array(ref['latency_ms']['wide']['raw'])
    raw={a:[] for a in ARMS}
    for a in [*ARMS,*reversed(ARMS)]:
        raw[a].append(replay(binary,a,'flux-2pps'))
    def stats(v):
        return [float(quant(v,p)) for p in (.5,.95,.99,1)]
    linux={a:np.mean(raw[a],axis=0) for a in ARMS}
    result=dict(sha256=hashlib.sha256(binary.read_bytes()).hexdigest(),n=len(win),
                linux={a:stats(v) for a,v in linux.items()},original_windows=stats(win),
                projected_convert=stats(win*linux['convert']/linux['wide']),raw=raw)
    (folder/'timing.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result['linux'],result['projected_convert'])


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('binary',type=Path)
    timing(**vars(p.parse_args()))
