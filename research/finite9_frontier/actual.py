"""Score only frozen choices against the simulator's real suffix."""
from collections import Counter
from statistics import mean
from collect import batch, DATA, ex, json
from rank import features, predict, choose
from probe import probe
import numpy as np


def main():
    frozen=json.loads((DATA/"choices.json").read_text())["records"]
    heads=json.loads((DATA/"heads.json").read_text())
    screen=batch("merge-first","audit")
    geom=probe(screen,"test","audit")
    actual=batch("first-actual","audit")
    records=[]
    for i,(r,q,a) in enumerate(zip(screen,geom,actual,strict=True)):
        assert r["observation"]==a["observation"]
        assert r["seed"]==a["seed"]
        for l,m in zip(r["labels"],a["labels"],strict=True):
            assert all(l[k]==m[k] for k in ("inputs","features","forecast_rating"))
        ranks={"base":0}
        for name,model in heads.items():
            p=predict(features(q)[None],model)[0]
            f=frozen[name][i]
            assert f["seed"]==r["seed"] and np.allclose(p,f["pred"]) and choose(p)==f["rank"]
            ranks[name]=choose(p)
        records.append(dict(seed=r["seed"],task=r["task"],ranks=ranks,
             costs={k:a["labels"][v]["costs"][0] for k,v in ranks.items()},
             finish={k:a["labels"][v]["rollouts"][0]["finish"] for k,v in ranks.items()}))
    stats={}
    for name in records[0]["costs"]:
        scores=[r["costs"][name] for r in records]
        groups=[[r["costs"][name]-r["costs"]["base"] for r in records if r["task"]==t]
                for t in ("fresh9","cap9")]
        s=dict(average=mean(scores),distribution=dict(Counter(scores)),left14=sum(v<=14 for v in scores),
               finish=dict(Counter(r["finish"][name] for r in records)),
               switches=sum(r["ranks"][name]!=0 for r in records),ci=ex.intervals(groups))
        print(name,s)
        stats[name]=s
    ex.save(DATA/"actual.json",dict(stats=stats,records=records))


if __name__=="__main__":
    main()
