"""Single frozen formal evaluation. No branching or seed-dependent model choice."""
import gzip
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor

out = Path(__file__).resolve().parent
binary = Path(sys.argv[1]).resolve()/"astra_9l"

def seed(i):
    return str(int.from_bytes(hashlib.sha256(f"kiwi-route-fit-v1/test/{i}".encode()).digest()[:8],"big"))

def play(i):
    for arm in (("base","trained") if i%2==0 else ("trained","base")):
        race(out/"test"/f"{i:03}-{arm}.gz", seed(i), arm)


def race(target, source, arm, model=out/"route-v1.txt"):
    if target.exists():
        return
    args = [binary,source,"9","0","formal",arm]
    if arm in ("trained","nine","double","resample","deep"):
        args.append(model)
    start = resource.getrusage(resource.RUSAGE_CHILDREN)
    raw = subprocess.check_output(["prlimit","--cpu=480:480","--",*args])
    stop = resource.getrusage(resource.RUSAGE_CHILDREN)
    header,body = raw.split(b"\n",1)
    end = json.loads(raw.splitlines()[-1])
    verify = "--replay" if end["status"]=="finish" else "--replay-cap"
    subprocess.run([binary,verify],input=raw,check=True)
    seconds = stop.ru_utime+stop.ru_stime-start.ru_utime-start.ru_stime
    meta = dict(json.loads(header),cpu_s=seconds)
    if arm in ("trained","nine","double","resample","deep"):
        meta["sha256"] = hashlib.sha256(model.read_bytes()).hexdigest()
    tmp = target.with_suffix(".tmp")
    tmp.write_bytes(gzip.compress(json.dumps(meta).encode()+b"\n"+body,mtime=0))
    os.replace(tmp,target)

if __name__=="__main__":
    (out/"test").mkdir(exist_ok=True)
    first = 4*int(sys.argv[2])
    with ProcessPoolExecutor(4) as pool:
        list(pool.map(play,range(first,first+4)))
