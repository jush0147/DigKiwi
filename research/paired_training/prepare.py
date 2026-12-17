"""Produce states without inspecting outcomes on the development or final panel."""
import gzip
import subprocess
import sys
import json
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from splits import seed

out=Path(__file__).resolve().parent
bins=Path(sys.argv[1]).resolve()
def run(i):
    data=subprocess.check_output([bins/"astra_9l",str(seed("train",i)),"9","0","quick","base"])
    _,*rows,end=map(json.loads,data.splitlines())
    return [dict(source=i,**{k:r[k] for k in ("turn","rows","deadline","g","hold","cur","q","mask","path")})
            for r in rows if r["hold"] and 1<=r["g"]<=5 and set(r["deadline"])=={" "}]
if __name__=="__main__":
    first,n=map(int,sys.argv[2:])
    target=out/f"pool-{first}-{n}.jsonl.gz"
    with ThreadPoolExecutor(3) as pool,gzip.open(target,"wt") as f:
        for game in pool.map(run,range(first,first+n)):
            for r in game:f.write(json.dumps(r,separators=(",",":"))+"\n")
