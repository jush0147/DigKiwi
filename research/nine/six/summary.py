"""Pair fresh and regression sources separately. Check unchanged R actions."""
from pathlib import Path
from statistics import mean
import csv,gzip,json

folder = Path(__file__).resolve().parent
def replay(p):
    with gzip.open(p) as f:
        meta,*ts,end=map(json.loads,f)
    return ts,end

data = list(csv.DictReader((folder/"games.csv").open()))
table = {(int(r["index"]),r["arm"]):r for r in data}
assert len(data)==len(table)==24
rows = []
for (i,a),r in table.items():
    name=f"{i:02}-{a}.gz"
    ts,end=replay(folder/"raw"/name)
    if a=="R" and i<8:
        previous,_=replay(folder.parent/"rolling/raw"/name)
        assert [t["path"] for t in ts]==[t["path"] for t in previous]
    for n in (6,9,12,18,25,50,75,91):
        idx=next((j for j,t in enumerate(ts) if t["remaining"]==100-n),None)
        if idx is None:
            continue
        t=ts[idx]
        rows.append(dict(index=i,arm=a,digs=n,locks=idx,
                         cells=sum(x.bit_count() for x in t["rows"][t["g"]:]),visible=t["g"]))
with (folder/"exits.csv").open("w") as f:
    w=csv.DictWriter(f,rows[0].keys(),lineterminator="\n")
    w.writeheader()
    w.writerows(rows)

out={}
for label,ids in (("repeat",range(8)),("fresh",range(8,12)),("all",range(12))):
    group={}
    for a in ("R","R6"):
        sample=[table[i,a] for i in ids]
        scores=[int(r["pieces"]) for r in sample if r["status"]=="finish"]
        total=lambda k:sum(float(r[k]) for r in sample)
        d=dict(scores=scores,finished=len(scores),mean=mean(scores) if scores else None,
               cpu=total("cpu_s")/len(ids),cpu_lock=total("cpu_s")/total("locks"),
               cpu_per_finish=total("cpu_s")/len(scores) if scores else None,
               calls=total("six_calls"),hits=total("six_hits"))
        if d["hits"]:
            d.update(reach=d["hits"]/d["calls"],best_locks=total("six_locks")/d["hits"])
        for n in (6,9,12,18,25,50,75,91):
            sub=[r for r in rows if r["index"] in ids and r["arm"]==a and r["digs"]==n]
            if len(sub)==len(ids):
                d[n]=[mean(r["locks"] for r in sub),mean(r["cells"] for r in sub)]
        group[a]=d
    delta=[int(table[i,"R6"]["cost"])-int(table[i,"R"]["cost"]) for i in ids]
    group.update(delta=delta,wins=sum(x<0 for x in delta),ties=delta.count(0),
                 losses=sum(x>0 for x in delta),cpu_ratio=group["R6"]["cpu"]/group["R"]["cpu"])
    out[label]=group
    print(label,group)
(folder/"split.json").write_text(json.dumps(out,indent=2)+"\n")
