"""Paired, nested training budgets. One source belongs to exactly one fold."""
from statistics import mean
import numpy as np
from collect import DATA, ex, JOBS
from fit_pool import TRAIN, fit, assess
from pool9 import history

ARMS={"144x1":(144,1),"72x2":(72,2),"48x3":(48,3),"144x3":(144,3),"gap144x3":(144,3),"mean144x3":(144,3)}
TASKS=("fresh9","cap9")


def sample(row,order,k):
    # One world has no sample variance. Use uniform weighting for every arm.
    return dict(row,candidates=[dict(c,average=mean(c["delta"][i] for i in order[:k]),se=0.)
                                for c in row["candidates"]])


def measure(head,row):
    a=assess(head,row)
    pairs=[(pred,c["average"]) for pred,c in zip(a["predictions"][1:],row["candidates"][1:])
           if 0<c["rating"]-row["candidates"][0]["rating"]<100]
    return dict(seed=row["seed"],task=row["task"],rank=a["rank"],delta=a["delta"],
                predictions=a["predictions"],sq=[(p-y)**2 for p,y in pairs],
                zero=[y*y for p,y in pairs])


def summary(records):
    return dict(mse=mean(x for r in records for x in r["sq"]),
                zero=mean(x for r in records for x in r["zero"]),
                switches=sum(r["rank"]!=0 for r in records)/len(records),
                delta=mean(r["delta"] for r in records))


def heads(train,rng):
    order={r["seed"]:rng.permutation(len(r["worlds"])).tolist() for r in train}
    models={arm:fit([sample(r,order[r["seed"]],k) for r in train[:n]],not arm.startswith(("gap","mean")))
            for arm,(n,k) in ARMS.items()}
    # Constant comparator with the same target clipping and per-source weights.
    targets=[]
    for r in train[:144]:
        a=sample(r,order[r["seed"]],3)["candidates"]
        vals=[float(np.clip(c["average"],-5,5)) for c in a[1:] if 0<c["rating"]-a[0]["rating"]<100]
        if vals:
            targets.append(mean(vals))
    models["mean144x3"]["close_race"].update(intercept=mean(targets),slope=0.)
    return models


def interleave(pools,rng):
    return [r for pair in zip(*(rng.permutation(p).tolist() for p in pools),strict=True) for r in pair]


def run():
    assert TRAIN==history()
    assert not {s for t,s in JOBS}&{r["seed"] for r in TRAIN}
    pools=[[r for r in TRAIN if r["task"]==t] for t in TASKS]
    assert all(len(p)==100 for p in pools)
    rng=np.random.default_rng(825929)
    for p in pools:
        rng.shuffle(p)
    # No model selection on the validation or external scores.
    frozen=heads(interleave(pools,rng),rng)
    ex.save(DATA/"heads.json",frozen)
    output={a:[] for a in ARMS}
    in_sample={a:[] for a in ARMS}
    for fold in range(5):
        test=[r for p in pools for r in p[20*fold:20*(fold+1)]]
        rest=[p[:20*fold]+p[20*(fold+1):] for p in pools]
        for rep in range(12):
            train=interleave(rest,rng)
            assert not {r["seed"] for r in train}&{r["seed"] for r in test}
            for arm,head in heads(train,rng).items():
                n,k=ARMS[arm]
                # Measure in-sample error on the same labels used for fitting.
                if k==3 and n==144:
                    in_sample[arm].extend(measure(head,r) for r in train[:n] if len(r["worlds"])==3)
                output[arm].extend(dict(measure(head,r),rep=rep,fold=fold) for r in test)
    # Paired source bootstrap conditional on the fitted folds.
    draws=np.random.default_rng(912345).integers(0,100,(2,10000,100))
    three={r["seed"] for r in TRAIN if len(r["worlds"])==3}
    stats={}
    for arm,records in output.items():
        s=summary(records)
        matrices=[]
        for t in TASKS:
            groups={}
            for r in records:
                if r["task"]==t:
                    groups.setdefault(r["seed"],[]).append(r)
            assert len(groups)==100 and all(len(g)==12 for g in groups.values())
            matrices.append([[sum(sum(r["sq"]) for r in g),sum(len(r["sq"]) for r in g),
                              mean(r["delta"] for r in g)] for _,g in sorted(groups.items())])
        v=sum(np.asarray(m)[d].sum(axis=1) for m,d in zip(matrices,draws))
        if arm=="144x1":
            ref=v
        diff=v[:,0]/v[:,1]-ref[:,0]/ref[:,1]
        s["mse_vs_wide_ci"]=np.quantile(diff,[.025,.975]).tolist()
        s["delta_ci"]=np.quantile(v[:,2]/200,[.025,.975]).tolist()
        if in_sample[arm]:
            s["train_three_world_subset"]=summary(in_sample[arm])
            s["held_three_world_subset"]=summary([r for r in records if r["seed"] in three])
        stats[arm]=s
        print(arm,s)
    ex.save(DATA/"cv.json",stats)


if __name__=="__main__":
    run()
