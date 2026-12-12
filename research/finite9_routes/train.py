"""Fit one conservative shortlist head on replicated pairwise improvements."""
from collections import defaultdict
from statistics import mean
import numpy as np
import json
import hashlib
import gzip
import sys
from pathlib import Path
from extract import archive
from mine import DATA, HERE, ex
from run import audited_game

START = {"fresh9": 10463091501, "cap9": 10478501241}
COUNT = 16
ex.PLAN["budget"]["game"] = {"cpu": 20, "wall": 70}


def train():
    pairs = {}
    def add(r,a,b,d1,d2):
        assert r["seed"] not in pairs
        if b["features"][0] not in (1,2):
            return
        x = [j-i for i,j in zip(a["features"]+a["future_features"],b["features"]+b["future_features"],strict=True)]
        positive = bool(d2) and mean(d1)<=-0.5 and mean(d2)<=-0.5 and sum(v<0 for v in d2)>sum(v>0 for v in d2)
        pairs[r["seed"]] = dict(task=r["task"],lock=r["lock"],delta_features=x,screen=d1,confirm=d2,
                               positive=positive,actions=[a["inputs"],b["inputs"]])

    def delta(r,idx):
        return [b-a for a,b in zip(r["labels"][0]["costs"],r["labels"][idx]["costs"],strict=True)]

    stable = defaultdict(list)
    for r in sorted(archive("stability","validation"),key=lambda x:x["world_offset"]):
        stable[r["seed"]].extend(delta(r,1))
    for r in archive("stability","validation"):
        if r["world_offset"]==64:
            d = stable[r["seed"]]
            assert len(d)==24
            add(r,*r["labels"],d[:12],d[12:])

    feature = {r["seed"]:r for r in ex.load(DATA/"features.jsonl.gz")}
    past = defaultdict(list)
    for phase in ["screen","test"]:
        for r in sorted(archive("proposal_sampling",phase),key=lambda x:x["offset"]):
            f = feature[r["seed"]]
            assert f["observation"] == r["observation"]
            a,b = f["labels"][:2]
            assert a["inputs"] == r["labels"][0]["inputs"]
            assert b["inputs"] == r["labels"][1]["inputs"]
            past[r["seed"]].extend(delta(r,1))
    for s,d in past.items():
        assert len(d)==28
        f = feature[s]
        add(f,*f["labels"][:2],d[:12],d[12:])

    summary = json.loads((DATA/"selection.json").read_text())
    for r in ex.load(DATA/"screen.jsonl.gz"):
        key = str(r["seed"])
        add(r,*r["labels"],summary["screen"][key],summary["confirm"].get(key,[]))
    # Cost-sensitive imitation. Unconfirmed wins carry no positive target.
    x = np.array([p["delta_features"] for p in pairs.values()])
    y = np.array([-1. if p["positive"] else 1. for p in pairs.values()])
    w = np.array([2. if p["positive"] else (0.25 if not p["confirm"] and mean(p["screen"])<0 else 1.)
                  for p in pairs.values()])
    scale = np.maximum(np.sqrt(np.mean(x*x,axis=0)),0.5)
    z = x/scale
    coef = np.linalg.solve((z.T*w)@z + 0.22*w.sum()*np.eye(z.shape[1]), (z.T*w)@y)/scale
    head = dict(columns=r["columns"],future_columns=r["future_columns"],weights=coef[:24].tolist(),
                future_weights=coef[24:].tolist(),intervention_margin=0.35)
    print("training",len(pairs),"positive",[k for k,p in pairs.items() if p["positive"]],
          "selected",int(sum(x@coef < -0.35)),flush=True)
    return pairs, head


def main(scratch):
    pairs,head = train()
    model = DATA/"head.json"
    for file,obj in [(model,head),(DATA/"training.json",pairs)]:
        if scratch=="audit":
            assert json.loads(file.read_text()) == json.loads(json.dumps(obj))
        else:
            ex.save(file,obj)
    sha = hashlib.sha256(model.read_bytes()).hexdigest()
    jobs = [(t,s,a) for t,start in START.items() for s in range(start,start+COUNT) for a in ("base","trained")]
    assert not {s for _,s,_ in jobs} & set(pairs)
    path = DATA/"games.jsonl.gz"
    if scratch!="audit":
        out = Path(scratch)
        out.mkdir(parents=True,exist_ok=True)
        def work(job):
            t,s,a=job
            file=out/f"{s}_{a}.json"
            if not file.exists():
                g=ex.call("game",["--rank-play",t,s,"screen","base" if a=="base" else model.relative_to(ex.ROOT)])
                audited_game(g)
                g.update(arm=a,head_sha=sha)
                ex.save(file,g)
        ex.execute(jobs,work,4)
        with gzip.open(path,"wt") as stream:
            for _,s,a in jobs:
                print(json.dumps(json.loads((out/f"{s}_{a}.json").read_text()),separators=(",",":")),file=stream)
    rows=ex.load(path)
    for r,job in zip(rows,jobs,strict=True):
        assert (r["task"],r["seed"],r["arm"])==job and r["head_sha"]==sha
        audited_game(r)
    report={}
    ds=[]
    for task in START:
        a,b=[[r for r in rows if r["task"]==task and r["arm"]==arm] for arm in ("base","trained")]
        for u,v in zip(a,b,strict=True):
            assert u["turns"][0]["before"]==v["turns"][0]["before"]
            assert [t["inputs"] for t in u["roll_in"]]==[t["inputs"] for t in v["roll_in"]]
        d=[ex.objective(v)-ex.objective(u) for u,v in zip(a,b,strict=True)]
        ds.append(d)
        switches=[sum(bool((t.get("rerank") or {}).get("chosen_rank")) for t in g["turns"]) for g in b]
        report[task]=dict(base=ex.group_stats(a,100,task),trained=ex.group_stats(b,100,task),
                          paired=ex.paired_stats(d),deltas=d,switches=switches)
    report["pooled"]=dict(mean=mean(map(mean,ds)),interval=ex.intervals(ds))
    print(report["pooled"])
    if scratch=="audit":
        assert json.loads((DATA/"games_summary.json").read_text())==json.loads(json.dumps(report))
    else:
        ex.save(DATA/"games_summary.json",report)


if __name__=="__main__":
    main(sys.argv[1])
