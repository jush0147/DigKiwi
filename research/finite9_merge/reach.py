"""Probe top-three geometry using only the observation at the chosen lock."""
from collections import Counter
import subprocess
from statistics import mean
from batch import DATA, HERE, JOBS, Path, sys, json, batch, ex, select
from pool9 import ARCHIVES

POOL=HERE.parent/"finite9_pool"


def history():
    for tag in ARCHIVES:
        for r in ex.load(HERE.parent/("finite9_"+tag+".jsonl.gz")):
            if r.get("kind","control")=="control":
                r["labels"]=r["labels"][:3]
                yield r


def probe(rows,tag,scratch):
    file=DATA/(tag+"_geometry.json")
    if scratch not in ("audit","reuse"):
        path=Path(scratch)/(tag+"_obs.json")
        path.parent.mkdir(parents=True,exist_ok=True)
        ex.save(path,[dict(id=str(i),before=r["observation"],remaining=r["remaining"]) for i,r in enumerate(rows)])
        cmd=["prlimit","--cpu=200:205","--",ex.BINARY,"--probe","worlds9",path]
        p=subprocess.run(cmd,cwd=ex.ROOT,capture_output=True,text=True,timeout=420)
        if p.returncode:
            raise RuntimeError(p.stderr)
        geometry=[json.loads(line) for line in p.stdout.splitlines()]
        ex.save(file,geometry)
    else:
        geometry=json.loads(file.read_text())
    for i,(q,r) in enumerate(zip(geometry,rows,strict=True)):
        assert int(q["id"])==i
        for a,b in zip(q["candidates"],r["labels"],strict=True):
            assert a["rating"]==b["forecast_rating"] and a["inputs"]==b["inputs"]
    return geometry


def reunion(a,b):
    for i,(x,y) in enumerate(zip(a["turns"],b["turns"])):
        if i and x["before"]==y["before"]:
            assert len(a["turns"])==len(b["turns"])
            return i
    return None


def rollout_cpu(c):
    turns=[t for f in c["rollouts"] for t in f["turns"]]
    if all("performance" in t for t in turns):
        return sum(t["performance"]["cpu_ns"] for t in turns)
    return None


def choices(rows,geometry,depth):
    result={}
    skipped=[]
    kept=[]
    for r,q in zip(rows,geometry,strict=True):
        base=r["labels"][0]
        ids=[0]
        for i,c in enumerate(r["labels"][1:],1):
            skip=any(layer[i] for layer in q["overlap"][:depth])
            if not skip:
                ids.append(i)
            (skipped if skip else kept).append(dict(
                difference=mean(c["costs"])-mean(base["costs"]),
                meet=[reunion(a,b) for a,b in zip(base["rollouts"],c["rollouts"],strict=True)],
                cpu_ns=rollout_cpu(c)))
        # The threshold in online.select assumes four worlds.
        if len(base["costs"])==4:
            pick=ids[select([r["labels"][i] for i in ids])] if len(ids)>1 else 0
            result[str(r["seed"])]=dict(eligible=ids,rank=pick)
    def summary(pairs):
        meets=[i for p in pairs for i in p["meet"]]
        return dict(pairs=len(pairs),worlds=len(meets),reunion=sum(i is not None for i in meets),
                    early=sum(i is not None and i<=depth for i in meets),
                    apparent_gains=sum(p["difference"]<=-0.5 for p in pairs),
                    cpu_seconds=sum(p["cpu_ns"] for p in pairs)/1e9 if all(p["cpu_ns"] is not None for p in pairs) else None)
    return dict(skip=summary(skipped),keep=summary(kept),choices=result)


def run(tag,scratch):
    rows=list(history()) if tag=="train" else batch("blind-first","audit")
    assert len(rows)==len({r["seed"] for r in rows})==(200 if tag=="train" else len(JOBS))
    geom=probe(rows,tag,scratch)
    report={str(d):choices(rows,geom,d) for d in [2,3]}
    for d,v in report.items():
        if tag=="train":
            del v["choices"]
        print(tag,d,v["skip"],v["keep"])
    file=DATA/(tag+"_selection.json")
    if scratch=="audit":
        assert json.loads(file.read_text())==report
    else:
        ex.save(file,report)


if __name__=="__main__":
    run(*sys.argv[1:])
