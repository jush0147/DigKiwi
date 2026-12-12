"""Paired results, independent replication, and post-hoc route diagnostics."""
from collections import Counter
from math import sqrt
from statistics import mean, median, stdev
import gzip
import json
import subprocess
from learn import here, train


def dist(rows,arm):
    a=[r[arm] for r in rows]
    scores=[s["score"] for s in a]
    cpu=sum(s["cpu_s"] for s in a)
    return dict(mean=mean(scores),median=median(scores),scores=dict(sorted(Counter(scores).items())),
                le13=sum(v<=13 for v in scores),ge17=sum(v>=17 for v in scores),
                finished=sum(s["status"]=="finish" for s in a),nodes=sum(s["nodes"] for s in a),
                cpu_s=cpu,cpu_per_game=cpu/len(a),cpu_per_lock=cpu/sum(s["pieces"] for s in a))


def comparison(rows,arm):
    d=[r["set"]["score"]-r[arm]["score"] for r in rows]
    margin={24:2.06865761,32:2.03951345}[len(d)]*stdev(d)/sqrt(len(d))
    return dict(d=d,mean=mean(d),ci95=[mean(d)-margin,mean(d)+margin],
                wins=sum(v<0 for v in d),ties=d.count(0),losses=sum(v>0 for v in d),
                changed=sum(r["first_change"][arm] is not None for r in rows))


def replay(folder,row,arm):
    with gzip.open(folder/"games"/f'{row["i"]:02}-{arm}.gz') as f:
        h,*steps,end=map(json.loads,f)
    assert h["args"][0]==row["seed"] and end["status"]=="finish"
    return train.replay(row["seed"],steps)[1]


def can_join(a,b,j,seed):
    if j+2>=len(a):
        return None
    payload=json.dumps(dict(a[j],goal=a[j+2]["obs"])).encode()
    _,_,alts=json.loads(subprocess.check_output([train.binary,"--nine-joins"],input=payload))
    for s in alts:
        if (s["swap"],s["rows"])==(b[j]["swap"],b[j]["after_rows"]):
            route=dict(seed=seed,prefix=[t["keys"] for t in b[:j+1]],
                       suffix=[s["keys"][1]]+[t["keys"] for t in a[j+2:]],shorter=len(a))
            subprocess.run([train.binary.parent/"astra_9l","--replay-finite-route"],
                           input=json.dumps(route).encode(),check=True)
            return route
    return None


def inspect(folder,row):
    a,b=[replay(folder,row,arm) for arm in ("original","set")]
    j=row["first_change"]["original"]-1
    assert a[j]["obs"]==b[j]["obs"]
    k=next((k+1 for k in range(j+1,min(len(a),len(b))) if a[k]["obs"]==b[k]["obs"]),None)
    return dict(i=row["i"],turn=j+1,delta=len(b)-len(a),equal_before=k,
                toward_original=can_join(a,b,j,row["seed"]),toward_set=can_join(b,a,j,row["seed"]))


def panel(folder,n):
    rows=json.loads((folder/"results.json").read_text())
    assert len(rows)==len({r["seed"] for r in rows})==n
    refs=["original","joined"] if n==24 else ["original"]
    s={arm:dist(rows,arm) for arm in [*refs,"set"]}
    for arm in refs:
        s["minus_"+arm]=comparison(rows,arm)
    changes=[inspect(folder,r) for r in rows if r["first_change"]["original"] is not None]
    print(folder.name,s)
    (folder/"summary.json").write_text(json.dumps(s,indent=2)+"\n")
    (folder/"divergence.json").write_text(json.dumps(changes,indent=2)+"\n")
    return {r["seed"] for r in rows}


if __name__=="__main__":
    previous={train.source(g["index"]) for g in train.routes()}
    for path in (here.parent/"test").glob("*-base.gz"):
        with gzip.open(path) as f:
            previous.add(json.loads(next(f))["args"][0])
    for name in ("joins/results.json","once/results.json","conditional/repeat/direct.json"):
        previous.update(r["seed"] for r in json.loads((here.parent/name).read_text()))
    for folder,n in [(here,24),(here/"confirm",32)]:
        seeds=panel(folder,n)
        assert previous.isdisjoint(seeds)
        previous.update(seeds)
