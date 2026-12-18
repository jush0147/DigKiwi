"""Supplementary single-process RPC replay on matching Windows fixture boards."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

import cadence
sys.path.append(str(cadence.HERE.parent/'cpu_slack'))
from calibrate import replay, quant


def run(folder,control,treatment):
    cadence.calibration(cadence.HERE/'results')
    bench=json.loads((cadence.HERE/'challenge-benchmark.json').read_bytes())
    win=np.asarray(bench['latency_ms']['wide']['raw'])
    binaries={'wide':control,'priority':treatment}
    raw={a:[] for a in binaries}
    for arm in ['wide','priority','priority','wide']:
        raw[arm].append(replay(binaries[arm],'wide','flux-2pps'))
    def ranks(x):
        return [float(quant(x,p)) for p in (.5,.95,.99,1)]
    base,new=(np.mean(raw[a],axis=0) for a in binaries)
    result=dict(sha256={a:sha256(b.read_bytes()).hexdigest() for a,b in binaries.items()},
                linux={a:ranks(np.mean(raw[a],axis=0)) for a in binaries},
                linux_ratio=float(new.sum()/base.sum()),windows_wide=ranks(win),
                projected_priority=ranks(win*new/base),raw_ms=raw)
    (folder/'rpc.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ['folder','control','treatment']:
        parser.add_argument(arg,type=Path)
    run(**vars(parser.parse_args()))
