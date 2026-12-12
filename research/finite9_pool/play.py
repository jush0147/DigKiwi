"""Paired whole-task baselines, conservative policy and threshold ablation."""
import json
import gzip
import hashlib
from pathlib import Path
from statistics import mean, median
import sys
from pool9 import DATA, CASES, ex
from fit_pool import TRAIN,fit

START={"fresh9":10717915267,"cap9":10751725341}
ARMS=("base","head","zero")


def run(scratch):
    head=json.loads((DATA/"head.json").read_text())
    assert head==fit(TRAIN)
    zero=dict(head,intervention_margin=0.)
    ex.save(DATA/"zero.json",zero)
    models={k:DATA/(k+".json") for k in ARMS[1:]}
    hashes={k:hashlib.sha256(p.read_bytes()).hexdigest() for k,p in models.items()}
    hashes["base"]=hashlib.sha256((ex.ROOT/"models/spatial_bc4.txt").read_bytes()).hexdigest()
    assert hashes["base"]==ex.PLAN["bc4_sha256"]
    jobs=[(t,s,a) for t,start in START.items() for s in range(start,start+16) for a in ARMS]
    assert not {s for t,s,a in jobs}&({r["seed"] for r in TRAIN}|{s for _,s in CASES})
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
        ex.execute(jobs,worker,4)
        with gzip.open(path,"wt") as f:
            for t,s,a in jobs:
                print(json.dumps(json.loads((out/f"{s}_{a}.json").read_text()),separators=(",",":")),file=f)
    rows=ex.load(path)
    for g,job in zip(rows,jobs,strict=True):
        a=g["arm"]
        assert (g["task"],g["seed"],a)==job and g["sha"]==hashes[a]
        ex.audited_game(g)
        switched=False
        for i,t in enumerate(g["turns"],1):
            b=t["performance"]["searches"][0]["branches"]
            assert b["beam_width"]==80 and not b["wide_endgame"] and not b["dedicated_endgame"]
            d=t.get("rerank")
            if d:
                assert a!="base" and i<=6 and not switched
                v=d["predicted_deltas"]
                assert all(x==0 for x,gap in zip(v,d["rating_gaps"],strict=True) if not 0<gap<100)
                assert d["chosen_rank"]==(v.index(min(v)) if min(v)<(-0.35 if a=="head" else 0) else 0)
                switched=d["chosen_rank"]!=0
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
