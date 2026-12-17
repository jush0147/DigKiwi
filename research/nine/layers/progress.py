"""Measure forecast drift and pace under each policy on its own trajectory."""
from pathlib import Path
import json,gzip,csv
from statistics import mean
folder=Path(__file__).resolve().parent
rows=[]
for path in sorted((folder/"raw").glob("*.gz")):
    meta,*ts,end=map(json.loads,gzip.open(path))
    a=meta["arm"]
    fields={}
    for t in ts:
        l=t["layer"]
        j=t["turn"]
        # Count the first six locks for all policies. No game can finish before lock 9.
        if j==6:
            fields["dug6"]=9-t["g"]
        if j==9: fields["dug9"]=9-t["g"]
        if j==0:
            picked=next(r for r in l["roots"] if r["id"]==l["pick"])
            fields.update(direct=picked["direct"]/100,known=picked["progress"]/100)
            if "rank" in l:
                fields.update(sample=l["rank"][0][1]/1000)
    rows.append(dict(index=int(path.name[:2]),arm=a,**fields))
with (folder/"pace.csv").open("w") as f:
    w=csv.DictWriter(f,fieldnames=["index","arm","direct","known","sample","dug6","dug9"],lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
for a in "DKME":
    group=[r for r in rows if r["arm"]==a]
    print(a,{k:round(mean(r[k] for r in group),3) for k in group[0] if k not in ("arm","index")})
