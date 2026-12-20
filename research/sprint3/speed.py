"""Serial decision cost on identical Windows observations. Times are measured on Linux."""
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


def benchmark(binary,output):
    source=(DEV/'windows.json').read_bytes()
    digest=sha256(source).hexdigest()
    assert digest=='16938b69f083a5c24ebc1bba11c5f6b0a667d0846b7458adbe976a454c639e48'
    data=json.loads(source)
    win=np.asarray(data['raw_ms']['wide_v2'])
    raw={a:[] for a in ARMS}
    diffs={a:[] for a in ARMS}
    counter=[]
    hashes={}
    matches=[m for m in data['matches'] if m['strategy']=='wide_v2']
    for i,m in enumerate(matches):
        trace=subprocess.check_output([binary/'windows-play','--strategy','wide_v2','--seed',m['seed'],'--trace'])
        turns=verify(m,trace)
        assert [t['observation']['locked'] for t in turns]==list(range(len(turns)))
        counter.extend(range(len(turns)))
        for arm in ARMS[i:]+ARMS[:i]:
            cmd=binary/('sprint-decide' if arm=='sprint' else 'windows-decide')
            hashes[cmd.name]=sha256(cmd.read_bytes()).hexdigest()
            latency,changed=measure(cmd,arm,turns)
            assert -1 not in changed
            if arm=='wide_v2':
                assert not changed
            if arm=='sprint':
                assert all(t<104 for t in changed)
            raw[arm].extend(latency)
            diffs[arm].append(changed)
    assert len(win)==len(counter)==521
    values={a:np.array(raw[a]) for a in ARMS}
    wide=values['wide_v2']
    phases={}
    for lo,hi in ((0,56),(56,80),(80,104),(104,240),(0,240)):
        mask=(np.asarray(counter)>=lo)&(np.asarray(counter)<hi)
        phases[str(lo)+'-'+str(hi)]=dict(
            n=int(mask.sum()),linux={a:stats(x[mask]) for a,x in values.items()},
            ratio={a:float(x[mask].sum()/wide[mask].sum()) for a,x in values.items()},
            changes={a:sum(lo<=j<hi for rows in diffs[a] for j in rows) for a in ARMS})
    record=dict(inputs=matches,source_sha256=digest,binaries=hashes,windows_wide=stats(win),
                projected={a:stats(win*x/wide) for a,x in values.items()},
                pooled={a:stats(x*win.sum()/wide.sum()) for a,x in values.items()},
                phases=phases,raw=raw,diffs=diffs)
    output.write_text(json.dumps(record,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('binary',type=Path)
    p.add_argument('output',type=Path)
    benchmark(**vars(p.parse_args()))
