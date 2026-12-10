"""Measure directly witnessed productive prefixes and zero-dig decisions at each fork."""
import csv
import gzip
import json
from pathlib import Path
out=Path(__file__).resolve().parent

def trace(path):
    return list(map(json.loads,gzip.open(path)))[1:]

def known_prefix(rows,t):
    state=rows[t]
    q=[state["cur"],*state["q"]]
    hold=state["hold"]
    assert hold is not None
    best=(0,0)
    for k,r in enumerate(rows[t:-1]):
        current=q[k] if k<len(q) else None
        swap="Hold" in r["path"]
        piece=hold if swap else current
        if piece is None or any(r["rows"][15:]) or any(c!=" " for c in r["deadline"]):break
        if swap: hold=current
        after=rows[t+k+1]
        left=after["g"] if "g" in after else 9-after["cleared"]
        best=min(best,(left-state["g"],k+1))
    return -best[0],best[1]

rows=[]
for game in csv.DictReader((out/"games.csv").open()):
    i,t=int(game["i"]),int(game["turn"])
    if game["source"]!="certify-high" or game["policy"]!="bc4":continue
    src=trace(out.parent/f"ceiling_proof/validation-{i}-certify-high.jsonl.gz")
    alt=trace(out/f"{i}-certify-high-{t}-bc4.jsonl.gz")
    d,k=known_prefix(alt,t)
    p=src[t]["plans"][0]
    rows.append(dict(index=i,turn=t,search_digs=p["digs"],search_locks=p["locks"],certified=p["certified"],
                     bc4_known_digs=d,bc4_known_locks=k,zero_plans=sum(r["plans"][-1]["digs"]==0 for r in src[i%4:-1])))
with (out/"windows.csv").open("w") as f:
    writer=csv.DictWriter(f,fieldnames=rows[0].keys(),lineterminator="\n")
    writer.writeheader();writer.writerows(rows)
