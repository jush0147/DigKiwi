"""Keep network size, random initialization, training data and targets fixed."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
import numpy as np

here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent))
import train


def fit(games,arm):
    start=time.process_time()
    args=() if arm=="original" else ("--"+arm,)
    data=train.data(games,feature_args=args)
    x,g,starts,y,target,w,idx,payload=data
    p,_=train.fit(data,np.arange(len(idx)),[],8)
    model=dict(embeddings=p[:-1].tolist(),head=p[-1].tolist())
    if arm!="original":
        model["preview"]=arm
    raw=(json.dumps(model,separators=(",",":"))+"\n").encode()
    if arm=="original":
        path=here.parent/"nine.json"
        assert path.read_bytes()==raw
    else:
        path=here/f"{arm}.json"
        path.write_bytes(raw)
    samples=np.arange(0,len(idx),29)
    exported=subprocess.check_output([train.binary,"--nine-features",path],
        input=b"\n".join(payload[j] for j in samples))
    scores=train.output(x,g,p)[0]
    checked=0
    for j,line in zip(samples,exported.splitlines(),strict=True):
        k,opts=json.loads(line)
        assert starts[j]+k==y[j]
        np.testing.assert_allclose(scores[starts[j]:starts[j+1]],[o[2] for o in opts],atol=.0001,rtol=0)
        checked+=len(opts)
    info=dict(sha256=hashlib.sha256(raw).hexdigest(),checked=checked,python_cpu_s=time.process_time()-start,
              demo_mae=float(np.mean(abs(scores[y]-target))),
              first=int(sum(scores[y]==np.minimum.reduceat(scores,starts[:-1]))))
    print(arm,info,flush=True)
    return info


if __name__=="__main__":
    games=train.routes()
    fit_info={name:fit(games,name) for name in ("original","sorted","ordered")}
    (here/"fit.json").write_text(json.dumps(fit_info,indent=2)+"\n")
