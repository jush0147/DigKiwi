"""Post-hoc diagnostic: keep only the first policy intervention."""
from train import DATA, ex, audited_game, Path, sys, gzip, json, mean
import hashlib


def main(scratch):
    model=DATA/"once.json"
    spec=dict(json.loads((DATA/"head.json").read_text()),max_switches=1)
    if scratch!="audit":
        ex.save(model,spec)
    assert json.loads(model.read_text())==spec
    sha=hashlib.sha256(model.read_bytes()).hexdigest()
    rows=ex.load(DATA/"games.jsonl.gz")
    base=[g for g in rows if g["arm"]=="base"]
    trained=[g for g in rows if g["arm"]=="trained"]
    path=DATA/"once.jsonl.gz"
    if scratch!="audit":
        out=Path(scratch)
        out.mkdir(exist_ok=True,parents=True)
        def work(g):
            dest=out/(str(g["seed"])+".json")
            if not dest.exists():
                r=ex.call("game",["--rank-play",g["task"],g["seed"],"screen",model.relative_to(ex.ROOT)])
                r.update(arm="once",head_sha=sha)
                audited_game(r)
                ex.save(dest,r)
        ex.execute(base,work,4)
        with gzip.open(path,"wt") as f:
            for g in base:
                print(json.dumps(json.loads((out/(str(g["seed"])+".json")).read_text()),separators=(",",":")),file=f)
    once=ex.load(path)
    for a,b,c in zip(base,trained,once,strict=True):
        audited_game(c)
        assert a["seed"]==b["seed"]==c["seed"] and c["head_sha"]==sha
        assert a["turns"][0]["before"]==c["turns"][0]["before"]
        def switched(g):
            return [i for i,t in enumerate(g["turns"]) if (t.get("rerank") or {}).get("chosen_rank")]
        assert switched(c)==switched(b)[:1]
        n=switched(b)[0]+1 if switched(b) else len(b["turns"])
        assert [t["inputs"] for t in b["turns"][:n]]==[t["inputs"] for t in c["turns"][:n]]
    report={}
    ds=[]
    for task in ("fresh9","cap9"):
        pairs=[(a,c) for a,c in zip(base,once) if a["task"]==task]
        d=[ex.objective(c)-ex.objective(a) for a,c in pairs]
        ds.append(d)
        report[task]=dict(once=ex.group_stats([c for a,c in pairs],100,task),paired=ex.paired_stats(d),deltas=d)
    report["pooled"]=dict(mean=mean(map(mean,ds)),interval=ex.intervals(ds))
    print(report["pooled"])
    if scratch=="audit":
        assert json.loads((DATA/"once_summary.json").read_text())==json.loads(json.dumps(report))
    else:
        ex.save(DATA/"once_summary.json",report)


if __name__=="__main__":
    main(sys.argv[1])
