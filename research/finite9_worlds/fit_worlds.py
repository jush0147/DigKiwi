"""Learn antisymmetric cost differences on every sampled pair within a shortlist."""
from itertools import combinations
from statistics import mean
import numpy as np
from extract import DATA, POOL, TRAIN, CHECK, ex, json, extract

ARMS={"gap":1,"prior":2,"world":6}
COLUMNS=json.loads((POOL/"data/head.json").read_text())["columns"]
MARGIN=0.05
SCORES=extract("audit")
FEATURES=["rating","beam","mean","median","vote","worst"]


def features(a,b):
    if not a["sampled"] or not b["sampled"]:
        return None
    u,x=a["sampled"]
    v,y=b["sampled"]
    if max(map(abs,x+y+[u,v]))>=100000:
        return None
    d=np.array(y)-x
    return np.array([(b["rating"]-a["rating"])/100,(v-u)/100,d.mean()/100,
                     np.median(d)/100,np.sign(d).mean(),(max(y)-max(x))/100])


def dataset():
    rows=[]
    for j,r in enumerate(TRAIN+CHECK):
        candidates=SCORES[j]["candidates"]
        for a,b in combinations(range(3),2):
            x=features(candidates[a],candidates[b])
            if x is None:
                continue
            u,v=[np.array(r["candidates"][i]["costs"]) for i in (a,b)]
            d=v-u
            rows.append(dict(source=j,seed=r["seed"],a=a,b=b,x=x.tolist(),
                             mean=float(d.mean()),var=float(d.var(ddof=1)/len(d))))
    return rows


def fit(rows,k):
    x=np.array([r["x"][:k] for r in rows])
    y=np.clip([r["mean"] for r in rows],-5,5)
    counts=np.bincount([r["source"] for r in rows])
    w=np.array([1/(counts[r["source"]]*(1+r["var"])) for r in rows])
    # No intercept: reversing a and b must negate both label and prediction.
    coef=np.linalg.solve((x.T*w)@x+0.08*w.sum()*np.eye(k),(x.T*w)@y)
    return coef.tolist()+[0.]*(6-k)


def evaluate(rows,coefs,indices):
    out=[]
    for i in indices:
        ps=[r for r in rows if r["source"]==i and r["a"]==0]
        estimates=[float(np.dot(coefs,p["x"])) for p in ps]
        best=min(range(len(ps)),key=estimates.__getitem__) if ps else None
        pick=ps[best] if best is not None and estimates[best]<-MARGIN else None
        out.append(dict(index=int(i),estimates=estimates,rank=pick["b"] if pick else 0,
                        delta=pick["mean"] if pick else 0.,
                        errors=[abs(s-p["mean"]) for p,s in zip(ps,estimates)]))
    return out


def main():
    rows=dataset()
    ex.save(DATA/"pairs.json",rows)
    train=[p for p in rows if p["source"]<200]
    print(len(train),len(set(p["source"] for p in train)))
    rng=np.random.default_rng(847673)
    fold=np.zeros(200,int)
    for t in ["fresh9","cap9"]:
        ids=[i for i,r in enumerate(TRAIN) if r["task"]==t]
        fold[rng.permutation(ids)]=np.arange(len(ids))%5
    results={}
    for arm,k in ARMS.items():
        weights=fit(train,k)
        ex.save(DATA/(arm+".json"),dict(columns=COLUMNS,weights=[0.]*24,world_weights=weights,
                  intervention_margin=MARGIN,lock_window=[1,6],max_switches=1))
        cv=[]
        for i in range(5):
            coef=fit([p for p in train if fold[p["source"]]!=i],k)
            cv+=evaluate(rows,coef,np.flatnonzero(fold==i))
        results[arm]={}
        for name,records in [("cv",cv),("legacy16",evaluate(rows,weights,range(200,216)))]:
            errors=[e for r in records for e in r["errors"]]
            report=dict(n=len(records),mae=mean(errors),count=len(errors),switches=sum(r["rank"]!=0 for r in records),
                        delta=mean(r["delta"] for r in records),wins=sum(r["delta"]<0 for r in records),
                        losses=sum(r["delta"]>0 for r in records))
            print(arm,name,report,weights)
            results[arm][name]=dict(report=report,records=records)
    ex.save(DATA/"predictions.json",results)


if __name__=="__main__":
    main()
