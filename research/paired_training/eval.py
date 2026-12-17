import gzip
import json
import os
import tempfile
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from splits import seed

out=Path(__file__).resolve().parent
bins=Path(sys.argv[1]).resolve()
split,arm=sys.argv[2:4]
assert split in ("dev","final","quick") and arm in ("base","300","1000")
if split=="final":
    decision=json.loads((out/"decision.json").read_text())
    assert decision["selected"] and arm in ("base",decision["selected"])
dest=out/split
dest.mkdir(exist_ok=True)
def run(i):
    filename=dest/f"{i:03}-{arm}.gz"
    if filename.exists():return
    args=[bins/"astra_9l",str(seed("dev" if split=="quick" else split,i)),"9","0","quick" if split=="quick" else "formal","base" if arm=="base" else "trained"]
    if arm!="base":args.append(out/f"model-{arm}.txt")
    started=time.monotonic()
    with tempfile.TemporaryFile() as log:
        proc=subprocess.Popen(["prlimit","--cpu=240:240","--",*args],stdout=log)
        _,status,metrics=os.wait4(proc.pid,0)
        proc.returncode=os.waitstatus_to_exitcode(status)
        if proc.returncode:
            raise subprocess.CalledProcessError(proc.returncode,args)
        log.seek(0)
        result=log.read()
    usage=dict(user_s=metrics.ru_utime,system_s=metrics.ru_stime,peak_kib=metrics.ru_maxrss)
    header,body=result.split(b"\n",1)
    result=json.dumps(dict(json.loads(header),usage=usage)).encode()+b"\n"+body
    end=json.loads(result.splitlines()[-1])
    subprocess.run([bins/"astra_9l","--replay" if end["status"]=="finish" else "--replay-cap"],input=result,check=True)
    filename.write_bytes(gzip.compress(result,mtime=0))
    print(i,arm,end,round(time.monotonic()-started,1),flush=True)
total = 200 if split == "final" else 12
start, stop = map(int, sys.argv[4:6]) if len(sys.argv) == 6 else (0, total)
assert 0 <= start < stop <= total
with ThreadPoolExecutor(4) as pool:
    list(pool.map(run, range(start, stop)))
