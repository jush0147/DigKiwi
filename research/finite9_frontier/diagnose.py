"""Post-hoc localization only. No policy fitting on these slices."""
from collections import Counter
from statistics import mean
from collect import DATA, ex, json


def slices(tag,geom):
    data=json.loads((DATA/(tag+".json")).read_text())["records"]
    g=json.loads((DATA/(geom+"_geometry.json")).read_text())
    out={}
    for k,rows in data.items():
        groups={"close":[],"far":[]}
        moves=[]
        for q,r in zip(g,rows,strict=True):
            for i,(p,y) in enumerate(zip(r["pred"],r["truth"],strict=True),1):
                gap=q["candidates"][i]["rating"]-q["candidates"][0]["rating"]
                groups["close" if gap<100 else "far"].append((p-y)**2)
                if i==r["rank"]:
                    moves.append(gap)
        out[k]=dict(groups={n:[len(v),mean(v)] for n,v in groups.items()},
                    switched_gaps=dict(Counter(moves)))
    out["hold_changes"]=sum(a["rank"]!=b["rank"] for a,b in zip(data["structure"],data["hold"],strict=True))
    out["empty_frontiers"]=sum(f[0]==10 for q in g for f in q["frontier"])
    return out


def check():
    report=dict(cv=slices("cv","train"),test=slices("choices","test"))
    stats=[]
    for a in ex.load(DATA/"confirm.jsonl.gz"):
        l,m=a["labels"]
        diffs=[y-x for x,y in zip(l["costs"],m["costs"],strict=True)]
        same=sum(f["turns"][1]["before"]==g["turns"][1]["before"]
                 for f,g in zip(l["rollouts"],m["rollouts"],strict=True))
        meet=sum(any(i>0 and u["before"]==v["before"] for i,(u,v) in
                     enumerate(zip(f["turns"],g["turns"])))
                 for f,g in zip(l["rollouts"],m["rollouts"],strict=True))
        stats.append(dict(seed=a["seed"],delta=mean(diffs),gap=m["forecast_rating"]-l["forecast_rating"],
                          matched_after_one=same,reunions=meet))
    report["confirm"]=stats
    report["conditional_delta"]=mean(r["delta"] for r in stats)
    report["all_delta"]=sum(r["delta"] for r in stats)/24
    print(report)
    ex.save(DATA/"diagnostic.json",report)


if __name__=="__main__":
    check()
