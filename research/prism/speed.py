"""Single process RPC timings on the identical 521 Windows observations."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

from draw import HERE,ARMS
sys.path.insert(0,str(HERE.parent/'relay'))
from relay.timing import DEV,measure,verify,stats


def benchmark(binary,output,cache):
    source=(DEV/'windows.json').read_bytes()
    digest=sha256(source).hexdigest()
    assert digest=='16938b69f083a5c24ebc1bba11c5f6b0a667d0846b7458adbe976a454c639e48'
    data=json.loads(source)
    raw={a:[] for a in ARMS}
    deviations={a:[] for a in ARMS}
    matches=[m for m in data['matches'] if m['strategy']=='wide_v2']
    for i,m in enumerate(matches):
        trace=(cache/(m['seed']+'.wide')).read_bytes() if cache else subprocess.check_output(
            [binary/'digkiwi-play','--strategy','wide','--seed',m['seed'],'--trace'])
        turns=verify(m,trace)
        for arm in ARMS[i:]+ARMS[:i]:
            times,changed=measure(binary/'digkiwi-decide',arm,turns)
            if arm=='wide':
                assert not changed
            raw[arm].extend(times)
            deviations[arm].append(changed)
    win=np.array(data['raw_ms']['wide_v2'])
    values={a:np.array(x) for a,x in raw.items()}
    assert all(len(x)==len(win)==521 for x in values.values())
    wide=values['wide']
    report=dict(inputs=matches,source_sha256=digest,decide=sha256((binary/'digkiwi-decide').read_bytes()).hexdigest(),
                windows_wide=stats(win),linux={k:stats(x) for k,x in values.items()},
                projected={k:stats(x*win/wide) for k,x in values.items()},
                pooled={k:stats(x*win.sum()/wide.sum()) for k,x in values.items()},
                changed={k:sum(map(len,v)) for k,v in deviations.items()},deviations=deviations,raw=raw)
    output.write_text(json.dumps(report,indent=2)+'\n')
    print(report['linux'],report['projected'],report['changed'])


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('binary',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--cache',type=Path)
    benchmark(**vars(p.parse_args()))
