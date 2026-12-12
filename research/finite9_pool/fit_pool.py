"""Uncertainty-weighted cost regression, scoring one shortlist per source."""
import json
from statistics import mean
import numpy as np
from pool9 import DATA,HERE,ex

LIMIT=100
MARGIN=0.35
RIDGE=0.35
COLUMNS=json.loads((HERE.parent/"finite9_rank/head.json").read_text())["columns"]
TRAIN=json.loads((DATA/"train.json").read_text())


def offers(r):
    base,*others=r["candidates"]
    for idx,c in enumerate(others,1):
        gap=c["rating"]-base["rating"]
        x=np.array(c["features"])-base["features"]
        yield idx,gap,x,c


def fit(rows,geometry=True):
    features,targets,weights=[],[],[]
    for r in rows:
        eligible=[v for v in offers(r) if 0<v[1]<LIMIT]
        for _,gap,x,c in eligible:
            features.append([gap,*x] if geometry else [gap])
            targets.append(np.clip(c["average"],-5,5))
            weights.append(1/(len(eligible)*(1+c["se"]**2)))
    x,y,w=map(np.asarray,(features,targets,weights))
    mu=np.average(x,axis=0,weights=w)
    bias=np.average(y,weights=w)
    scale=np.maximum(np.sqrt(np.average((x-mu)**2,axis=0,weights=w)),0.5)
    z=(x-mu)/scale
    coef=np.linalg.solve((z.T*w)@z+RIDGE*w.sum()*np.eye(x.shape[1]),(z.T*w)@(y-bias))/scale
    return dict(columns=COLUMNS,weights=coef[1:].tolist() if geometry else [0.]*24,
                close_race=dict(exclusive_limit=LIMIT,intercept=float(bias-mu@coef),slope=float(coef[0])),
                intervention_margin=MARGIN,max_switches=1,lock_window=[1,6])


def assess(head,r):
    rule=head["close_race"]
    predictions=[0.]
    errors=[]
    for _,gap,x,c in offers(r):
        if 0<gap<rule["exclusive_limit"]:
            pred=float(x@head["weights"]+rule["intercept"]+rule["slope"]*gap)
            errors.append(abs(pred-c["average"]))
        else:
            pred=0.
        predictions.append(pred)
    chosen=int(np.argmin(predictions)) if min(predictions)<-head["intervention_margin"] else 0
    return dict(seed=r["seed"],predictions=predictions,rank=chosen,delta=r["candidates"][chosen]["average"],errors=errors)


def stats(records):
    delta=[r["delta"] for r in records]
    err=[e for r in records for e in r["errors"]]
    return dict(n=len(delta),switches=sum(r["rank"]!=0 for r in records),mean=mean(delta),
                wins=sum(d<0 for d in delta),losses=sum(d>0 for d in delta),
                eligible=len(err),mae=mean(err) if err else None)


def learn():
    # Fixed source folds, stratified by entrance. Each subset is nested.
    rng=np.random.default_rng(948219)
    pools=[[r for r in TRAIN if r["task"]==t] for t in ("fresh9","cap9")]
    for pool in pools:
        rng.shuffle(pool)
        assert len(pool)==100
    records={}
    for name,n,geometry in [("gap",160,False),("n50",50,True),("n100",100,True),("n160",160,True)]:
        scored=[]
        for i in range(5):
            train,test=[],[]
            for pool in pools:
                test.extend(pool[20*i:20*(i+1)])
                rest=pool[20*(i+1):]+pool[:20*i]
                train.extend(rest[:n//2])
            assert len(train)==n and not {r["seed"] for r in train}&{r["seed"] for r in test}
            head=fit(train,geometry)
            scored.extend(assess(head,r) for r in test)
        assert len({r["seed"] for r in scored})==200
        records[name]=dict(stats=stats(scored),predictions=scored)
        print(name,stats(scored))
    ex.save(DATA/"folds.json",records)
    ex.save(DATA/"head.json",fit(TRAIN))


if __name__=="__main__":
    learn()
