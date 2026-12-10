"""Known-source lower bounds at the first different resulting game state."""
import csv
import gzip
import json
from pathlib import Path
out=Path(__file__).resolve().parent

def read(name):
    return list(map(json.loads,gzip.open(out/name)))

def observation(row):
    if "status" in row:return (row["status"],row["cleared"])
    return tuple(row[k] for k in ("rows","deadline","cur","hold","q","g"))

def prefix_score(trace,start):
    root=trace[start]
    q=[root["cur"],*root["q"]]
    hold=root["hold"]
    pos=0
    best=(0,0)
    for j in range(start,len(trace)-1):
        row=trace[j]
        cur=q[pos] if pos<len(q) else None
        if "Hold" in row["path"]:
            if hold is None:
                pos+=1
                played=q[pos] if pos<len(q) else None
            else:
                played=hold
            hold=cur
        else:played=cur
        pos+=1
        if played is None or any(row["rows"][15:]) or any(c!=" " for c in row["deadline"]):break
        after=trace[j+1]
        left=after.get("g",9-after.get("cleared",0))
        best=min(best,(left-root["g"],j+1-start))
    return -best[0],best[1]

rows=[]
for i in range(8):
    base=read(f"validation-{i}-bc4.jsonl.gz")
    high=read(f"validation-{i}-certify-high.jsonl.gz")
    for j in range(i%4+1,min(len(base),len(high))-1):
        assert observation(base[j])==observation(high[j])
        if observation(base[j+1])==observation(high[j+1]):continue
        p=high[j]["plans"][0]
        d,k=prefix_score(base,j)
        rows.append(dict(index=i,turn=high[j]["turn"],g=high[j]["g"],max_plan=p["digs"],locks=p["locks"],
                         certified=p["certified"],bc4_prefix_digs=d,bc4_prefix_locks=k))
        break
with (out/"divergence.csv").open("w") as f:
    writer=csv.DictWriter(f,fieldnames=rows[0].keys(),lineterminator="\n")
    writer.writeheader();writer.writerows(rows)
