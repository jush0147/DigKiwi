"""Prespecified paired distributions and checkpoint interventions."""
import csv
import json
from pathlib import Path
import sys

import numpy as np

from draw import HERE, SIZES
sys.path.append(str(HERE.parent / "tail_value"))
from tail_stats import series, parts, compare, interval, paired_hit


def distribution(folder):
    with (folder/"paired.csv").open() as f:
        rows=list(csv.DictReader(f))
    res={"arms":{},"paired":{}}
    for arm,total in SIZES.items():
        for n in sorted({90,total}):
            games=series(rows,arm)[:n]
            assert len(games)==n
            d=np.array([int(r["digs"]) for r in games])
            won=[r for r in games if int(r["finish175"])]
            res["arms"][f"{arm}-{n}"]=dict(n=n,**parts(d),worst=int(d.min()),best=int(d.max()),
                ge={str(k):int((d>=k).sum()) for k in range(86,101)},finish175=len(won),
                fastest=min((int(r["locks175"]) for r in won),default=None),
                from_ge90=sum(int(r["digs"])>=90 for r in won))
    for a,b,n in [("pivot","wide",180),("pivot","kite",180),("wide","kite",180),
                  ("pivot","wide",90),("pivot","blend",90),("pivot","surge",90),
                  ("blend","wide",90),("surge","wide",90),("haste","pivot",90),
                  ("haste","wide",90),("haste","kite",90)]:
        res["paired"][f"{a}-{b}-{n}"]=compare(rows,a,b,n)
    (folder/"tail.json").write_text(json.dumps(res,indent=2,allow_nan=False)+"\n")


def summarize(rows,include,weights):
    group=[r for r in rows if include(r)]
    n=len(group)
    if not n:
        return {"n":0}
    a=np.array([r["base12"] for r in group])
    b=np.array([r["pivot12"] for r in group])
    origins=np.array([r["i"] for r in group])
    counts=np.bincount(origins,minlength=weights.shape[1])
    denom=weights@counts
    def estimate(x,ids=origins):
        if not len(x):
            return None
        totals=np.bincount(ids,weights=x,minlength=weights.shape[1])
        size=denom if ids is origins else weights@np.bincount(ids,minlength=weights.shape[1])
        valid=size>0
        reps=(weights[valid]@totals)/size[valid]
        return dict(**interval(np.mean(x),reps),valid=len(reps))
    alt=np.array([bool(r["alt"]) for r in group])
    d=np.array([r["second12"]-r["base12"] for r in group if r["alt"]])
    return dict(n=n,origins=len(set(origins)),changed=sum(r["changed"] for r in group),
        alternative_n=len(d),second_better=int((d>0).sum()),second_tied=int((d==0).sum()),
        two_line_gap=int((abs(d)>=2).sum()),second_better_rate=estimate(d>0,origins[alt]),
        second_gain=estimate(d,origins[alt]),opportunity=estimate(np.maximum(d,0),origins[alt]),
        pivot_gain6=estimate(np.array([r["pivot6"]-r["base6"] for r in group])),
        pivot_gain12=estimate(b-a), better=int((b>a).sum()),worse=int((b<a).sum()),
        proxy8=paired_hit(b>=8,a>=8),proxy8_gain=estimate((b>=8).astype(int)-(a>=8).astype(int)))


def forks(folder):
    with (folder/"checkpoints.csv").open() as f:
        rows=[{k:int(v) if v else None for k,v in r.items()} for r in csv.DictReader(f)]
    n=SIZES["wide"]
    assert len(rows)==3*n and {r["i"] for r in rows}==set(range(n))
    weights=np.random.default_rng(75611).multinomial(n,np.full(n,1/n),size=10000).astype(float)
    rules=dict(all=lambda r:True, other=lambda r:r["stage"]<2, early=lambda r:r["stage"]==2,
               common_leaders=lambda r:r["stage"]==2 and r["joint6"]>=5,
               large_gap=lambda r:r["stage"]==2 and r["joint6"]<5,
               twelve=lambda r:r["stage"]==3, challenge=lambda r:r["stage"]>=4,
               changed_by_challenge=lambda r:r["stage"]==5, disagreement=lambda r:r["disagree"]==1)
    res={k:summarize(rows,rule,weights) for k,rule in rules.items()}
    # Cluster uncertainty for the difference in the rate of a superior
    # alternative. Sites from the same draw must be resampled together.
    def sums(rule):
        keep=[r for r in rows if rule(r) and r["alt"]]
        ids=[r["i"] for r in keep]
        wins=[r["second12"]>r["base12"] for r in keep]
        return (weights@np.bincount(ids,weights=wins,minlength=n),
                weights@np.bincount(ids,minlength=n))
    x,a=sums(rules["challenge"])
    y,b=sums(rules["early"])
    ok=(a>0)&(b>0)
    if ok.any():
        estimate=res["challenge"]["second_better_rate"]["value"]-res["early"]["second_better_rate"]["value"]
        res["challenge_minus_early"]=interval(estimate,x[ok]/a[ok]-y[ok]/b[ok])
    (folder/"forks.json").write_text(json.dumps(res,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    assert __debug__
    folder=Path(sys.argv[1])
    distribution(folder)
    forks(folder)
