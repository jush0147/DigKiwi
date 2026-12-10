"""Re-evaluate each open decision at ten times the per-query budget, offline."""
from concurrent.futures import ThreadPoolExecutor
import csv
import gzip
import json
from pathlib import Path
import subprocess
import sys

out=Path(__file__).resolve().parent
bins=Path(sys.argv[1]).resolve()
def run(i):
    src=out.parent/f"rolling_exact/base-{i}.jsonl.gz"
    data=subprocess.check_output(["prlimit","--cpu=180:180","--",bins/"known_window",str(i),"96","certify","240000"],input=gzip.decompress(src.read_bytes()))
    subprocess.run([bins/"astra_9l","--replay"],input=data,check=True)
    (out/f"audit-{i}.jsonl.gz").write_bytes(gzip.compress(data,mtime=0))
    base=list(map(json.loads,gzip.open(out/f"fresh-{i}.jsonl.gz")))
    shadow=list(map(json.loads,data.splitlines()))
    assert len(base)==len(shadow)
    rows=[]
    for a,b in zip(base[1:-1],shadow[1:-1]):
        assert a["path"]==b["path"] and a["rows"]==b["rows"]
        for phase,(p,q) in enumerate(zip(a.get("plans",[]),b.get("plans",[]))):
            assert p["keys"]==q["keys"] and p["certified"]==q["certified"]
            if p["certified"]:continue
            audit=q["audit"]
            old=(-p["digs"],p["locks"])
            new=(-audit["digs"],audit["locks"])
            assert new<=old
            rows.append(dict(case=i,turn=a["turn"],phase=phase,old_digs=-old[0],old_locks=old[1],
                             digs=-new[0],locks=new[1],improved=new<old,certified=audit["certified"],cpu_us=audit["cpu_us"]))
    return rows

with ThreadPoolExecutor(3) as pool:
    rows=[r for group in pool.map(run,range(4)) for r in group]
with (out/"audit.csv").open("w") as f:
    w=csv.DictWriter(f,fieldnames=rows[0].keys(),lineterminator="\n")
    w.writeheader();w.writerows(rows)
