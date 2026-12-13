"""Summarize actual paired games, keeping the selected rescue example separate."""
from collections import Counter,defaultdict
from pathlib import Path
import csv,gzip,json

here=Path(__file__).resolve().parent
def load(name):
    with (here/f"{name}.csv").open() as f:
        return [{k:(v if k=="tag" else float(v) if k=="cpu" else int(v) if v else None)
                 for k,v in r.items()} for r in csv.DictReader(f)]

obs=load("observed")
rows=[r for r in obs if r["tag"]!="extra"]
assert len(rows)==34 and len(set(r["tag"] for r in rows))==29
changed=[r for r in rows if r["pieces"]!=r["original"]]
print("changed",changed)
summary=dict(join=Counter(str(r["join"]) for r in rows),
             deltas=Counter(r["pieces"]-r["original"] for r in rows),
             all_join=sum(all(r["join"] for r in rows if r["tag"]==tag)
                          for tag in set(r["tag"] for r in rows)),
             changed_states=len(set(r["tag"] for r in changed)),
             observed_cpu=sum(r["cpu"] for r in obs))
print(summary)
if not (here/"future.csv").exists():quit()
data=load("future")
table={}
for tag in sorted(set(r["tag"] for r in data)):
    values=defaultdict(dict)
    streams={}
    for r in data:
        if r["tag"]!=tag:continue
        i,j,base=r["pick"],r["j"],r["base"]
        with gzip.open(here/"raw"/f"{tag}-{i}-{j}.gz") as f:
            stream=json.loads(next(f))["stream"]
        assert streams.setdefault(j,stream)==stream
        assert j not in values[i]
        values[i][j]=r["pieces"]
    assert len(set(streams.values()))==8
    scores={i:[v[j] for j in range(8)] for i,v in values.items()}
    chosen=min(scores,key=lambda i:(sum(scores[i][:4]),i))
    delta=[a-b for a,b in zip(scores[chosen][4:],scores[base][4:])]
    table[tag]=dict(base=base,chosen=chosen,pieces=scores,validation_delta=delta)
    print(tag,table[tag])
summary.update(future_cpu=sum(r["cpu"] for r in data),cases=table)
(here/"summary.json").write_text(json.dumps(summary,indent=2)+"\n")

if (here/"near.csv").exists():
    comparisons=[]
    for r in load("near"):
        i,n=r["tag"].split("-")
        with gzip.open(here.parent/f"layers/raw/{i}-M.gz") as f:
            t=json.loads(f.readlines()[int(n)])
        l=t["layer"]
        (a,s),(b,u)=l["rank"][:2]
        assert (a,b)==(r["base"],r["pick"]) and 0<u-s<=100
        roots={x["id"]:x for x in l["roots"]}
        diff={k:roots[b][k]-roots[a][k] for k in ("direct","progress")}
        diff["mean"]=(sum(roots[b]["scores"])-sum(roots[a]["scores"]))/len(l["queues"])
        comparisons.append(dict(tag=r["tag"],gap=u-s,**diff,delta=r["pieces"]-r["original"],join=r["join"]))
    assert len(comparisons)==29
    with (here/"signals.csv").open("w") as f:
        w=csv.DictWriter(f,list(comparisons[0]),lineterminator="\n")
        w.writeheader()
        w.writerows(comparisons)
    summary["near_cpu"]=sum(r["cpu"] for r in load("near"))
    summary["signals"]={}
    for k in ("all","mean","progress","direct"):
        selected=[r for r in comparisons if k=="all" or r[k]<0]
        group=[r["delta"] for r in selected]
        summary["signals"][k]=dict(count=len(group),wins=sum(v<0 for v in group),
            ties=group.count(0),losses=sum(v>0 for v in group),deltas=Counter(group),
            joins=sum(bool(r["join"]) for r in selected))
    print(summary["signals"])
    (here/"summary.json").write_text(json.dumps(summary,indent=2)+"\n")
