"""Exploratory only. Replay prior frozen decisions by entrance, with no refit."""
import json
import sys

from frozen import PREVIOUS, DATA, HERE, ex, WEIGHTS
from analyze_replica import paired_report
from collect_replica import event, pairs


def project(rows):
    w = json.loads(WEIGHTS.read_text())
    selected = []
    for x,y in pairs(rows):
        r = event(x,y)
        take = r and sum(a*b for a,b in zip(w,r["diff"],strict=True))<0
        selected.append(y if take else x)
    return rows[::2],selected


def explore():
    first = project(ex.load(PREVIOUS/"valid.jsonl.gz"))
    other = HERE.parent/"finite9_replication/data"
    second = project(ex.load(other/"actual.jsonl.gz"))
    live = ex.load(DATA/"live.jsonl.gz")
    latest = (live[::2],live[1::2])
    groups = dict(first=first,second=second,latest=latest)
    result = {}
    for task in ("fresh9","cap9"):
        split = {}
        for name,(x,y) in groups.items():
            ds = [ex.objective(b)-ex.objective(a) for a,b in zip(x,y,strict=True) if a["task"]==task]
            split[name] = dict(n=len(ds),total=sum(ds),mean=sum(ds)/len(ds))
        pool = [g for x,_ in groups.values() for g in x if g["task"]==task]
        alt = [g for _,y in groups.values() for g in y if g["task"]==task]
        assert len({g["seed"] for g in pool})==len(pool)==100
        ds = [ex.objective(b)-ex.objective(a) for a,b in zip(pool,alt,strict=True)]
        split["pooled"] = ex.paired_stats(ds)
        split["le13"] = [sum(ex.objective(g)<=13 for g in gs) for gs in (pool,alt)]
        result[task] = split
    result["combined"] = paired_report([g for x,_ in groups.values() for g in x],
                                      [g for _,y in groups.values() for g in y])
    return result


if __name__=="__main__":
    report=explore()
    print(report)
    file=DATA/"strata.json"
    if sys.argv[1]=="audit":
        assert json.loads(file.read_text())==json.loads(json.dumps(report))
    else:
        ex.save(file,report)
