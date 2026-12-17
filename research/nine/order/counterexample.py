"""Play both orders from the same archived prefix with each full search."""
import gzip
import json
import os
import subprocess
from races import game,here,weights
from experiment import history,complete

case=next(x for x in json.load(gzip.open(here/"inversion.json.gz")) if x["i"]==28)
with gzip.open(here.parent/"test/028-base.gz") as f:
    h,*steps,end=map(json.loads,f)
prefix=[s["path"] for s in steps[:10]]
seed=h["args"][0]
src=complete(list(history(steps))[-1],"nine-order-case-28")
env={k:v for k,v in os.environ.items() if not k.startswith("NINE_")}
out=[]
for arm in ("original","swapped"):
    trials=[x for x in case["trials"] if x[arm]["route"]]
    assert len(trials)==1 and len(trials[0][arm]["route"])==5
    obs=case[arm]
    pos=obs["draws"]-5
    stream=src[:pos]+"".join(obs["q"])+src[pos+5:]
    for model,path in [("witness",weights["original"]),*weights.items()]:
        moves=prefix+trials[0][arm]["route"] if model=="witness" else prefix
        raw=subprocess.check_output([game,seed,"9","0","formal","nine",path,"conditional"],
            input=json.dumps(dict(prefix=moves,stream=stream)).encode(),env=env)
        subprocess.run([game,"--replay"],input=raw,check=True)
        header,*turns,end=map(json.loads,raw.splitlines())
        assert all(turns[10][k]==obs[k] for k in obs if k not in ("nodes","path"))
        assert (turns[10]["nodes"]==0)==(model=="witness")
        print(arm,model,turns[10]["path"],len(turns)-10)
        out.append(dict(order=arm,model=model,header=header,turns=turns,end=end))
(here/"case28.json.gz").write_bytes(gzip.compress(json.dumps(out).encode(),mtime=0))
