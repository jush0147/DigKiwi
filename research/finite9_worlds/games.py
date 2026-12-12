"""Whole-task paired games with nested score features."""
import json
import gzip
import hashlib
from pathlib import Path
from statistics import mean, median
import sys
from extract import DATA, TRAIN, CHECK, ex
from fit_worlds import MARGIN

START={"fresh9":10931764213,"cap9":10982764411}
ARMS=("base","gap","prior","world")


def validate(g,weights):
    ex.audited_game(g)
    a=g["arm"]
    switched=False
    for i,t in enumerate(g["turns"],1):
        b=t["performance"]["searches"][0]["branches"]
        assert b["beam_width"]==80 and not b["wide_endgame"] and not b["dedicated_endgame"]
        d=t.get("rerank")
        if d:
            assert a!="base" and i<=6 and not switched
            values=d["world_inputs"]
            v=d["predicted_deltas"]
            for x,pred in zip(values,v,strict=True):
                expected=0. if x is None else sum(i*j for i,j in zip(x,weights[a],strict=True))
                assert abs(expected-pred)<1e-9
            assert d["chosen_rank"]==(v.index(min(v)) if min(v)<-MARGIN else 0)
            switched=d["chosen_rank"]!=0


def run(scratch):
    models={k:DATA/(k+".json") for k in ARMS[1:]}
    weights={k:json.loads(p.read_text())["world_weights"] for k,p in models.items()}
    hashes={k:hashlib.sha256(p.read_bytes()).hexdigest() for k,p in models.items()}
    hashes["base"]=hashlib.sha256((ex.ROOT/"models/spatial_bc4.txt").read_bytes()).hexdigest()
    assert hashes["base"]==ex.PLAN["bc4_sha256"]
    jobs=[(t,s,a) for t,start in START.items() for s in range(start,start+24) for a in ARMS]
    assert not {s for t,s,a in jobs}&({r["seed"] for r in TRAIN}|{r["seed"] for r in CHECK})
    path=DATA/"games.jsonl.gz"
    if scratch!="audit":
        out=Path(scratch)
        out.mkdir(parents=True,exist_ok=True)
        def worker(job):
            t,s,a=job
            dest=out/f"{s}_{a}.json"
            if not dest.exists():
                r=ex.call("game",["--rank-play",t,s,"screen","base" if a=="base" else models[a].relative_to(ex.ROOT)])
                ex.audited_game(r)
                r.update(arm=a,sha=hashes[a])
                ex.save(dest,r)
        pilot=[j for j in jobs if j[1]<START[j[0]]+2]
        ex.execute(pilot,worker,4)
        first=[json.loads((out/f"{s}_{a}.json").read_text()) for _,s,a in pilot]
        ticks=sum(g["cpu_ticks"] for g in first)
        print("Pilot CPU",ticks/100,flush=True)
        assert ticks<=7500
        for g in first:
            validate(g,weights)
        ex.execute([j for j in jobs if j not in pilot],worker,4)
        with gzip.open(path,"wt") as f:
            for t,s,a in jobs:
                print(json.dumps(json.loads((out/f"{s}_{a}.json").read_text()),separators=(",",":")),file=f)
    rows=ex.load(path)
    for g,job in zip(rows,jobs,strict=True):
        a=g["arm"]
        assert (g["task"],g["seed"],a)==job and g["sha"]==hashes[a]
        validate(g,weights)
    report={}
    ds={k:[] for k in ARMS[1:]}
    for t in START:
        report[t]={}
        base=[g for g in rows if g["task"]==t and g["arm"]=="base"]
        for arm in ARMS:
            group=[g for g in rows if g["task"]==t and g["arm"]==arm]
            turns=[u for g in group for u in g["turns"]]
            s=ex.group_stats(group,100,t)
            s.update(locks=len(turns),peak_rss_kib_median=median(g["peak_rss_kib"] for g in group),
                     mlp=sum(p["mlp_evals"] for u in turns for c in u["performance"]["searches"] for p in c["phases"]))
            report[t][arm]=s
            if arm=="base":
                continue
            d=[]
            switches=[]
            for a,g in zip(base,group,strict=True):
                assert a["seed"]==g["seed"] and [u["inputs"] for u in a["roll_in"]]==[u["inputs"] for u in g["roll_in"]]
                i=next((j for j,u in enumerate(g["turns"]) if (u.get("rerank") or {}).get("chosen_rank")),None)
                for x,y in zip(a["turns"][:i],g["turns"][:i],strict=True):
                    assert x["inputs"]==y["inputs"] and x["before"]==y["before"]
                if i is not None:
                    assert a["turns"][i]["before"]==g["turns"][i]["before"]
                switches.append(None if i is None else i+1)
                d.append(ex.objective(g)-ex.objective(a))
            ds[arm].append(d)
            s.update(delta=d,switches=switches,paired=ex.paired_stats(d))
    report["pooled"]={a:dict(mean=mean(map(mean,v)),interval=ex.intervals(v)) for a,v in ds.items()}
    print(report["pooled"])
    if scratch=="audit":
        assert json.loads((DATA/"games_summary.json").read_text())==json.loads(json.dumps(report))
    else:
        ex.save(DATA/"games_summary.json",report)


if __name__=="__main__":
    run(sys.argv[1])
