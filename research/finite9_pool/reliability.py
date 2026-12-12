"""Within-position diagnostic. Never choose using the scored suffix."""
from collections import Counter
import itertools
from statistics import mean
import json
from pool9 import DATA,ex,collect,compact,history
from fit_pool import TRAIN,fit,assess,stats


def check(rows):
    assert len({r["seed"] for r in rows})==len(rows)
    outcomes=Counter(v for r in rows for c in r["candidates"] for v in c["outcomes"])
    out=dict(n=len(rows),outcomes=dict(outcomes),
             options=sum(len(r["candidates"])-1 for r in rows),
             apparent_gains=sum(c["average"]<=-0.5 for r in rows for c in r["candidates"][1:]))
    for restricted in (False,True):
        records=[]
        for r in rows:
            base,*alts=r["candidates"]
            eligible=[(i,c) for i,c in enumerate(alts,1) if not restricted or 0<c["rating"]-base["rating"]<100]
            results=[]
            for pair in itertools.combinations(range(len(r["worlds"])),2):
                avg,rank=min([(mean(c["delta"][j] for j in pair),i) for i,c in eligible]+[(0,0)])
                if avg>-0.5:
                    rank=0
                    avg=0
                unseen=mean(v for j,v in enumerate(r["candidates"][rank]["delta"]) if j not in pair)
                results.append((rank!=0,avg,unseen))
            rate,selected,test=map(mean,zip(*results))
            records.append(dict(seed=r["seed"],task=r["task"],frequency=rate,screen=selected,independent=test))
        # Overlapping suffix splits are correlated. Resample entire sources.
        groups=[[r["independent"] for r in records if r["task"]==t] for t in ("fresh9","cap9")]
        assert len(groups[0])==len(groups[1])
        out["near" if restricted else "all"]=dict(
            rate=mean(r["frequency"] for r in records),screen=mean(r["screen"] for r in records),
            independent=mean(r["independent"] for r in records),interval=ex.intervals(groups),records=records)
    return out


if __name__=="__main__":
    assert TRAIN==history()
    test=[compact(r,"external") for r in collect("audit")]
    assert test==json.loads((DATA/"external.json").read_text())
    tails=[s for r in TRAIN+test for s in r["worlds"]]
    assert len(set(tails))==len(tails)
    report={"train":check(TRAIN),"external":check(test)}
    for name,head in [("head",fit(TRAIN)),("zero",dict(fit(TRAIN),intervention_margin=0.)),("gap",fit(TRAIN,False))]:
        preds=[assess(head,r) for r in test]
        report[name]=dict(stats=stats(preds),predictions=preds)
        print(name,stats(preds))
    for tag in ("train","external"):
        for arm in ("all","near"):
            print(tag,arm,{k:v for k,v in report[tag][arm].items() if k!="records"})
        print(report[tag]["outcomes"],report[tag]["apparent_gains"])
    ex.save(DATA/"reliability.json",report)
