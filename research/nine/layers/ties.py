"""Count tied winners in baseline games and distinguish identical simulation scores."""
import json,gzip,csv
from pathlib import Path
folder=Path(__file__).resolve().parent
rows=[]
for file in sorted((folder/"raw").glob("*-M.gz")):
    _,*ts,_=map(json.loads,gzip.open(file))
    for t in ts:
        l=t["layer"]
        if "rank" not in l:continue
        scores={r["id"]:r["scores"] for r in l["roots"]}
        a,b=l["rank"][:2]
        top=[i for i,s in l["rank"] if s==a[1]]
        rows.append(dict(index=int(file.name[:2]),lock=t["turn"]+1,g=t["g"],gap=b[1]-a[1],
                         tied=len(top),identical=sum(scores[i]==scores[a[0]] for i in top)))
with (folder/"ties.csv").open("w") as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
for key in ("tied","identical"):
    group=[r for r in rows if r[key]>1]
    print(key,len(group),len(rows),len({r["index"] for r in group}))
