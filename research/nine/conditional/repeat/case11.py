"""Post-hoc replay of a failure. Restore Nine after 0, 1, 2 or 3 overrides."""
import gzip
import json
import os
import subprocess
from run import out
from experiment import game, model, history, complete


def load(arm):
    with gzip.open(out/"new"/f"11-{arm}.gz") as f:
        h,*turns,end=map(json.loads,f)
    return h["args"][0],turns


if __name__=="__main__":
    seed,a=load("original")
    seed2,b=load("direct")
    source=list(history(b))[-1]
    assert seed==seed2 and source.startswith(list(history(a))[-1])
    assert a[0]==b[0] and a[1]["path"]!=b[1]["path"]
    q=complete(source,"case11-padding")
    env={k:v for k,v in os.environ.items() if not k.startswith("NINE_")}
    for n in (2,3,4):
        prefix=[s["path"] for s in b[:n]]
        path=out/f"11-prefix{n}.gz"
        if not path.exists():
            raw=subprocess.check_output(["prlimit","--cpu=90:90","--",game,seed,"9","0","formal","nine",model,"conditional"],
                input=json.dumps(dict(stream=q,prefix=prefix)).encode(),env=env)
            path.write_bytes(gzip.compress(raw,mtime=0))
        raw=gzip.decompress(path.read_bytes())
        h,*turns,end=map(json.loads,raw.splitlines())
        assert end["status"]=="finish"
        assert h["stream"]==q and [s["path"] for s in turns[:n]]==prefix
        assert source.startswith(list(history(turns))[-1])
        if n==4:
            assert turns[n:]==b[n:]
        subprocess.run([game,"--replay"],input=raw,check=True)
        print(n,end["pieces"],flush=True)
