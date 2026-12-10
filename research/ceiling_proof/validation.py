"""Eight new source seeds, two per opening. Frozen 24k/240k vs formal BC-4."""
import csv
import gzip
import hashlib
import importlib.util
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import resource
import subprocess

out=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("experiment",out.parent/"rolling_exact/run.py")
exp=importlib.util.module_from_spec(spec)
spec.loader.exec_module(exp)
exp.out=out
def run(i):
    prefix=i%4
    seed=int.from_bytes(hashlib.sha256(f"DigKiwi/ceiling-paired/v1/{i}".encode()).digest()[:8],"big")
    before=resource.getrusage(resource.RUSAGE_CHILDREN)
    data=subprocess.check_output(["prlimit","--cpu=240:240","--",exp.bins/"astra_9l",str(seed),"9",str(prefix),"formal","base"])
    after=resource.getrusage(resource.RUSAGE_CHILDREN)
    base_cpu=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime
    src=out/f"validation-{i}-bc4.jsonl.gz"
    src.write_bytes(gzip.compress(data,mtime=0))
    subprocess.run([exp.bins/"astra_9l","--replay"],input=data,check=True)
    rows=[]
    for mode in ("certify","certify-high"):
        result=exp.run(f"validation-{i}-{mode}",src,prefix,mode)
        rows.append(dict(index=i,seed=seed,prefix=prefix,bc4_cpu=base_cpu,**result))
    return rows
if __name__=="__main__":
    with ProcessPoolExecutor(3) as pool:
        rows=[r for group in pool.map(run,range(8)) for r in group]
    with (out/"validation.csv").open("w") as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys(),lineterminator="\n")
        w.writeheader();w.writerows(rows)
