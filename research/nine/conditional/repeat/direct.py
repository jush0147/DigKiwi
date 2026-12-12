"""Fresh full races. Only the searcher can choose a different action."""
import gzip
import hashlib
import json
import os
import resource
import subprocess
from concurrent.futures import ProcessPoolExecutor
from run import out
from experiment import game, model, history


def play(i):
    seed = str(int.from_bytes(hashlib.sha256(f"nine-direct-top3-v1/{i}".encode()).digest()[:8],"big"))
    records, turns = {}, {}
    for arm in (["original","direct"] if i%2==0 else ["direct","original"]):
        env = {k:v for k,v in os.environ.items() if not k.startswith("NINE_")}
        if arm=="direct":
            env["NINE_DIRECT_TOP3"]="1"
        path = out/"new"/f"{i:02}-{arm}.gz"
        if not path.exists():
            start = resource.getrusage(resource.RUSAGE_CHILDREN)
            p = subprocess.run(["prlimit","--cpu=90:90","--",game,seed,"9","0","formal","nine",model],
                capture_output=True,env=env,check=True)
            stop = resource.getrusage(resource.RUSAGE_CHILDREN)
            first,body = p.stdout.split(b"\n",1)
            log = p.stderr.decode().splitlines()
            assert all(line.startswith("NINE_DIRECT ") for line in log)
            h = dict(json.loads(first),arm=arm,sha256=hashlib.sha256(model.read_bytes()).hexdigest(),
                cpu_s=stop.ru_utime+stop.ru_stime-start.ru_utime-start.ru_stime,log=log)
            path.write_bytes(gzip.compress(json.dumps(h).encode()+b"\n"+body,mtime=0))
        raw = gzip.decompress(path.read_bytes())
        h,*t,end = map(json.loads,raw.splitlines())
        assert h["args"][:5]==[seed,"9","0","formal","nine"] and h["arm"]==arm
        assert h["sha256"]==hashlib.sha256(model.read_bytes()).hexdigest()
        assert end["status"] in ("finish","cap")
        subprocess.run([game,"--replay" if end["status"]=="finish" else "--replay-cap"],input=raw,check=True)
        turns[arm]=t
        records[arm]=dict(**end,score=end["pieces"] if end["status"]=="finish" else 49,
            nodes=sum(x["nodes"] for x in t),cpu_s=h["cpu_s"],log=h["log"])
    a,b=turns["original"],turns["direct"]
    streams = [list(history(t))[-1] for t in (a,b)]
    assert max(streams,key=len).startswith(min(streams,key=len))
    diff = next((k for k,(x,y) in enumerate(zip(a,b),1) if x["path"]!=y["path"]),None)
    assert not records["original"]["log"]
    if diff:
        assert 1<=diff<=4 and records["direct"]["log"]
        assert all(a[diff-1][k]==b[diff-1][k] for k in a[diff-1] if k!="path")
    else:
        assert a==b
    return dict(i=i,seed=seed,first_change=diff,**records)


if __name__=="__main__":
    (out/"new").mkdir(exist_ok=True)
    with ProcessPoolExecutor(4) as pool:
        rows = list(pool.map(play,range(16)))
    (out/"direct.json").write_text(json.dumps(rows,indent=2)+"\n")
