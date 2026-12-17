"""Replay the frozen panel and compare every decision at the same observation."""
import csv
import gzip
import importlib.util
import json
from collections import Counter
from pathlib import Path
out=Path(__file__).resolve().parent
prev=out.parent/"rolling_exact"
spec=importlib.util.spec_from_file_location("experiment", prev/"run.py")
exp=importlib.util.module_from_spec(spec)
spec.loader.exec_module(exp)
exp.out=out

def records(path):
    return list(map(json.loads,gzip.decompress(path.read_bytes()).splitlines()))

rows=[exp.run("tail",out.parent/"zero_local/raw/7-A.jsonl.gz",181)]
for i in range(4):
    rows.append(exp.run(f"fresh-{i}",prev/f"base-{i}.jsonl.gz",i))
counts=Counter()
changes=[]
for row in rows:
    name=row["case"]
    old,new=(records(folder/f"{name}.jsonl.gz") for folder in (prev,out))
    assert len(old)==len(new)
    for a,b in zip(old[1:-1],new[1:-1]):
        for k in ("turn","rows","deadline","cur","hold","q","g","path"):
            assert a[k]==b[k],(name,a["turn"],k)
        if name=="tail":continue
        assert len(a.get("plans",[]))==len(b.get("plans",[]))
        for phase,(p,q) in enumerate(zip(a.get("plans",[]),b.get("plans",[]))):
            assert p["keys"]==q["keys"]
            assert not p["certified"] or q["certified"]
            qa={(d,k):(s,w,r) for d,k,s,w,r in q["queries"]}
            for d,k,s,w,r in p["queries"]:
                if r=="ceiling_bound":counts[qa[d,k][0]]+=1
            changes.append(dict(case=name,turn=a["turn"],phase=phase,old=p["certified"],new=q["certified"]))
for filename,data in [("games.csv",rows),("decisions.csv",changes)]:
    with (out/filename).open("w") as f:
        wr=csv.DictWriter(f,fieldnames=data[0].keys(),lineterminator="\n")
        wr.writeheader();wr.writerows(data)
print(counts)
