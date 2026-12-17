"""Paired complete finite 9L evaluation. No runtime policy overrides."""
import gzip
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor

here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/"conditional"))
from experiment import game,history,model
models=dict(original=model,joined=here/"joined.json")


def run_models(i,tag,folder,weights_by_arm):
    key=hashlib.sha256(f"{tag}/{i}".encode()).digest()
    seed=str(int.from_bytes(key[:8],"big"))
    fit=json.loads((folder/"fit.json").read_text())
    games,records,streams={},{},[]
    env={k:v for k,v in os.environ.items() if not k.startswith("NINE_")}
    for arm,weights in weights_by_arm.items():
        digest=hashlib.sha256(weights.read_bytes()).hexdigest()
        assert digest==fit[arm]["sha256"]
        path=folder/"games"/f"{i:02}-{arm}.gz"
        if not path.exists():
            start=resource.getrusage(resource.RUSAGE_CHILDREN)
            raw=subprocess.check_output(["prlimit","--cpu=90:90","--",game,seed,"9","0","formal","nine",weights],env=env)
            stop=resource.getrusage(resource.RUSAGE_CHILDREN)
            head,body=raw.split(b"\n",1)
            h=dict(json.loads(head),arm=arm,sha256=digest,cpu_s=stop.ru_utime+stop.ru_stime-start.ru_utime-start.ru_stime)
            path.write_bytes(gzip.compress(json.dumps(h).encode()+b"\n"+body,mtime=0))
        raw=gzip.decompress(path.read_bytes())
        h,*t,end=map(json.loads,raw.splitlines())
        assert h["args"][:5]==[seed,"9","0","formal","nine"]
        assert h["sha256"]==digest and h["arm"]==arm
        assert end["status"] in ("finish","cap")
        subprocess.run([game,"--replay" if end["status"]=="finish" else "--replay-cap"],input=raw,check=True)
        streams.append(list(history(t))[-1])
        games[arm]=t
        records[arm]=dict(**end,score=end["pieces"] if end["status"]=="finish" else 49,
                          cpu_s=h["cpu_s"],nodes=sum(x["nodes"] for x in t))
    assert all(max(streams,key=len).startswith(s) for s in streams)
    return seed,records,games


def divergence(left,right):
    first=None
    for a,b in zip(left,right):
        assert all(a[k]==b[k] for k in a if k not in ("path","nodes"))
        if a["path"]!=b["path"]:
            first=a["turn"]+1
            break
    return first


def play(i):
    order={k:models[k] for k in list(models)[::(-1)**i]}
    seed,records,games=run_models(i,"nine-joins-v1",here,order)
    first=divergence(games["original"],games["joined"])
    print(i,records["original"]["score"],records["joined"]["score"],flush=True)
    return dict(i=i,seed=seed,first_change=first,**records)


if __name__=="__main__":
    (here/"games").mkdir(exist_ok=True)
    with ProcessPoolExecutor(4) as pool:
        rows=list(pool.map(play,range(24)))
    (here/"results.json").write_text(json.dumps(rows,indent=2)+"\n")
