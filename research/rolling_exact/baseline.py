import concurrent.futures
import gzip
import hashlib
import json
from pathlib import Path
import resource
import subprocess
import sys

out=Path(__file__).resolve().parent
bins=Path(sys.argv[1]).resolve()
def run(i):
    seed=int.from_bytes(hashlib.sha256(f"DigKiwi/rolling-exact/v1/{i}".encode()).digest()[:8],"big")
    before=resource.getrusage(resource.RUSAGE_CHILDREN)
    data=subprocess.check_output(["prlimit","--cpu=240:240","--",bins/"astra_9l",str(seed),"9",str(i),"formal","base"])
    after=resource.getrusage(resource.RUSAGE_CHILDREN)
    subprocess.run([bins/"astra_9l","--replay"],input=data,check=True)
    (out/f"base-{i}.jsonl.gz").write_bytes(gzip.compress(data,mtime=0))
    return dict(seed=seed,prefix=i,cpu_s=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime)
if __name__=="__main__":
    with concurrent.futures.ProcessPoolExecutor(3) as pool: rows=list(pool.map(run,range(4)))
    (out/"baseline.json").write_text(json.dumps(rows,indent=2)+"\n")
