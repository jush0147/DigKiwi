"""Post-hoc path convergence, using only archived paired continuations."""
from collections import defaultdict
from extract import DATA,ex,json
from pool9 import ARCHIVES, HERE as POOL


def measure(a,b):
    x,y=a["turns"],b["turns"]
    if a["finish"]!="finished" or b["finish"]!="finished":
        raise ValueError("incomplete path")
    for i in range(1,min(len(x),len(y))):
        if x[i]["before"]==y[i]["before"]:
            assert len(x)==len(y)
            assert all(p["inputs"]==q["inputs"] for p,q in zip(x[i:],y[i:]))
            return i
    return None


if __name__=="__main__":
    groups=defaultdict(list)
    for tag in ARCHIVES:
        for row in ex.load(POOL.parent/("finite9_"+tag+".jsonl.gz")):
            if row.get("kind","control")!="control":
                continue
            base,*other=row["labels"][:3]
            for alt in other:
                for a,b in zip(base["rollouts"],alt["rollouts"],strict=True):
                    i=measure(a,b)
                    record=(i,len(a["turns"])==len(b["turns"]))
                    groups["all"].append(record)
                    if alt["forecast_rating"]-base["forecast_rating"]<100:
                        groups["close"].append(record)
    stats={k:dict(n=len(v),ties=sum(t for i,t in v),reunions=sum(i is not None for i,t in v),
                  early=sum(i is not None and i<=4 for i,t in v)) for k,v in groups.items()}
    for row in ex.load(DATA/"repeat.jsonl.gz"):
        a,b=row["labels"]
        stats[str(row["seed"])]=[measure(x,y) for x,y in zip(a["rollouts"],b["rollouts"],strict=True)]
    print(stats)
    ex.save(DATA/"reunions.json",stats)
