"""Matched continuations on validation states. Rules and the hidden streams stay fixed."""
import csv
import gzip
import json
from pathlib import Path
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

out=Path(__file__).resolve().parent
bins=Path(sys.argv[1]).resolve()
def run(job):
    i,source,turn,policy=job
    src=out.parent/f"ceiling_proof/validation-{i}-{source}.jsonl.gz"
    data=gzip.decompress(src.read_bytes())
    hdr,*steps,end=map(json.loads,data.splitlines())
    seed=hdr["args"][0]
    if policy=="bc4":
        cmd=[bins/"astra_9l",seed,"9",str(turn),"formal","base","continuation"]
        stdin=json.dumps([r["path"] for r in steps[:turn]]).encode()
    else:
        cmd=[bins/"known_window",str(turn),"96","certify-high"]
        stdin=data
    raw=subprocess.check_output(["prlimit","--cpu=180:180","--",*cmd],input=stdin)
    _,*trace,last=map(json.loads,raw.splitlines())
    for a,b in zip(steps[:turn+1],trace[:turn+1]):
        assert all(a[k]==b[k] for k in ("rows","deadline","cur","q","hold","g","remaining","spawned"))
    assert last["status"] in ("finish","cap")
    subprocess.run([bins/"astra_9l","--replay" if last["status"]=="finish" else "--replay-cap"],input=raw,check=True)
    (out/f"{i}-{source}-{turn}-{policy}.jsonl.gz").write_bytes(gzip.compress(raw,mtime=0))
    return dict(i=i,source=source,turn=turn,remaining=trace[turn]["g"],policy=policy,status=last["status"],
                locks=last["pieces"],cleared_total=last["cleared"],original_suffix=len(steps)-turn,
                original_status=end["status"])

jobs=[(0,s,6,p) for s in ("bc4","certify-high") for p in ("bc4","certify-high")]
for i in (2,5,7):
    tr=list(map(json.loads,gzip.open(out.parent/f"ceiling_proof/validation-{i}-certify-high.jsonl.gz")))[1:-1]
    # Probe at the start of the first spell with seven consecutive non-dig locks.
    t=next(j for j in range(i%4,len(tr)-7) if tr[j]["g"]==tr[j+7]["g"])
    jobs.append((i,"certify-high",t,"bc4"))
with ThreadPoolExecutor(3) as pool:
    rows=list(pool.map(run,jobs))
with (out/"games.csv").open("w") as f:
    w=csv.DictWriter(f,fieldnames=rows[0].keys(),lineterminator="\n")
    w.writeheader();w.writerows(rows)
