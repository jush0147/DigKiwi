"""Exploratory only. Recover once on six prior starts with multiple changes."""
import gzip
import json
from trial import here,play

old=here.parent/"conditional/repeat"
rows=[]
for r in json.loads((old/"direct.json").read_text()):
    if len(r["direct"]["log"])<2:
        continue
    i=r["i"]
    record,steps=play(-1 if i==11 else -100-i,r["seed"],"once")
    with gzip.open(old/"new"/f"{i:02}-direct.gz") as f:
        h,*before,end=map(json.loads,f)
    assert h["args"][0]==r["seed"]
    assert len(record["changes"])==1
    n=record["changes"][0]["turn"]
    assert before[:n]==steps[:n]
    k=next(k for k,(a,b) in enumerate(zip(steps,before)) if a["path"]!=b["path"])
    assert n<=k<4 and steps[:k]==before[:k]
    assert all(steps[k][name]==before[k][name] for name in steps[k] if name!="path")
    rows.append(dict(i=i,original=r["original"]["score"],once=record["score"],
                     repeat=r["direct"]["score"],first=n,second=k+1))
assert len(rows)==6
(here/"previous.json").write_text(json.dumps(rows,indent=2)+"\n")
print(rows)
