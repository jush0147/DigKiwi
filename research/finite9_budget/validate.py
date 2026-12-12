"""Two disjoint four-world batches and one independent simulator deal."""
from collections import Counter
from statistics import mean, variance
from itertools import combinations
import numpy as np
from collect import DATA, ex, batch, sys, json
from budget import TASKS, TRAIN, measure, summary
from pool9 import compact


def pick(y,ids):
    cost=y[:,ids].mean(axis=1)
    return int(cost.argmin()) if cost.min()<=-.5 else 0


def diagnostic(rows):
    labels=[c["delta"] for r in rows for c in r["candidates"][1:]
            if 0<c["rating"]-r["candidates"][0]["rating"]<100]
    # Conditional variance of a sample mean estimated from paired differences.
    noise=mean(variance(d)/len(d) for d in labels)
    total=variance(mean(d) for d in labels)
    return dict(pairs=len(labels),mean_delta=mean(mean(d) for d in labels),
                variance_of_means=total,estimated_noise=noise,residual=total-noise)


def inspect(rows):
    records=[]
    for r in rows:
        y=np.array([c["delta"] for c in r["candidates"]])
        a,b=y[:,:4].mean(axis=1),y[:,4:].mean(axis=1)
        ranks={"base":0,"first4":pick(y,range(4)),"next4":pick(y,range(4,8)),"all8":pick(y,range(8))}
        split={}
        for k in (1,2,4):
            results=[]
            for ids in combinations(range(8),k):
                rank=pick(y,ids)
                rest=sorted(set(range(8))-set(ids))
                results.append([rank!=0,y[rank,list(ids)].mean(),y[rank,rest].mean()])
            split[str(k)]=np.mean(results,axis=0).tolist()
        records.append(dict(seed=r["seed"],task=r["task"],a=a.tolist(),b=b.tolist(),
                            ranks=ranks,split=split))
    return records


def freeze():
    rows=[compact(r,"test") for r in batch("merge-first","audit")]
    assert len({v for r in rows for v in r["worlds"]})==96
    assert not {v for r in rows for v in r["worlds"]}&{v for r in TRAIN for v in r["worlds"]}
    records=inspect(rows)
    scores={}
    for arm,head in json.loads((DATA/"heads.json").read_text()).items():
        preds=[measure(head,r) for r in rows]
        scores[arm]=summary(preds)
        for rec,p in zip(records,preds,strict=True):
            assert rec["seed"]==p["seed"]
            rec["ranks"][arm]=p["rank"]
    for k in ("1","2","4"):
        groups=[[r["split"][k][2] for r in records if r["task"]==t] for t in TASKS]
        print(k,np.mean([r["split"][k] for r in records],axis=0),ex.intervals(groups))
    report=dict(records=records,external=scores,train=diagnostic(TRAIN),test=diagnostic(rows))
    print(report["train"],report["test"],scores)
    ex.save(DATA/"choices.json",report)


def evaluate():
    frozen=json.loads((DATA/"choices.json").read_text())["records"]
    rows=batch("merge-first","audit")
    actual=batch("first-actual","audit")
    assert inspect([compact(r,"test") for r in rows])==[
        dict(r,ranks={k:r["ranks"][k] for k in ("base","first4","next4","all8")}) for r in frozen]
    records=[]
    for r,a,f in zip(rows,actual,frozen,strict=True):
        assert r["observation"]==a["observation"] and r["seed"]==a["seed"]==f["seed"]
        for x,y in zip(r["labels"],a["labels"],strict=True):
            assert all(x[k]==y[k] for k in ("inputs","forecast_rating","features"))
        records.append(dict(seed=r["seed"],task=r["task"],
            costs={k:a["labels"][v]["costs"][0] for k,v in f["ranks"].items()},
            finish={k:a["labels"][v]["rollouts"][0]["finish"] for k,v in f["ranks"].items()}))
    result={}
    for k in records[0]["costs"]:
        values=[r["costs"][k] for r in records]
        groups=[[r["costs"][k]-r["costs"]["base"] for r in records if r["task"]==t] for t in TASKS]
        result[k]=dict(average=mean(values),distribution=dict(Counter(values)),
                       left14=sum(v<=14 for v in values),interval=ex.intervals(groups),
                       finish=dict(Counter(r["finish"][k] for r in records)),
                       switches=sum(f["ranks"][k]!=0 for f in frozen))
        print(k,result[k])
    ex.save(DATA/"actual.json",dict(records=records,result=result))


if __name__=="__main__":
    {"freeze":freeze,"evaluate":evaluate}[sys.argv[1]]()
