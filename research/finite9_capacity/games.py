"""Independent 9L stress test of the no-intercept separating hyperplane."""
import gzip
import hashlib
import json
from pathlib import Path
from statistics import mean,median
import sys
from repeat import DATA, TRAIN, ex
from run import audited_game

START={"fresh9":10572815121,"cap9":10590965141}
N=16
ex.PLAN["budget"]["game"]={"cpu":25,"wall":90}


def games(scratch):
    head=DATA/"linear.json"
    sha=hashlib.sha256(head.read_bytes()).hexdigest()
    jobs=[(t,s,a) for t,start in START.items() for s in range(start,start+N) for a in ("base","linear")]
    path=DATA/"games.jsonl.gz"
    if scratch!="audit":
        out=Path(scratch)
        out.mkdir(exist_ok=True,parents=True)
        def worker(job):
            t,s,a=job
            dest=out/f"{s}_{a}.json"
            if not dest.exists():
                g=ex.call("game",["--rank-play",t,s,"screen","base" if a=="base" else head.relative_to(ex.ROOT)])
                audited_game(g)
                g.update(arm=a,head_sha=sha)
                ex.save(dest,g)
        ex.execute(jobs,worker,4)
        with gzip.open(path,"wt") as f:
            for _,s,a in jobs:
                print(json.dumps(json.loads((out/f"{s}_{a}.json").read_text()),separators=(",",":")),file=f)
    rows=ex.load(path)
    for g,job in zip(rows,jobs,strict=True):
        assert (g["task"],g["seed"],g["arm"])==job and g["head_sha"]==sha
        assert str(g["seed"]) not in TRAIN
        audited_game(g)
        decisions=[t["rerank"] for t in g["turns"] if t.get("rerank")]
        assert g["arm"]=="linear" or not decisions
        assert sum(d["chosen_rank"]>0 for d in decisions)<=1
        for d in decisions:
            v=d["predicted_deltas"]
            assert d["chosen_rank"]==(v.index(min(v)) if min(v)<-0.35 else 0)
        for t in g["turns"]:
            b=t["performance"]["searches"][0]["branches"]
            assert not b["dedicated_endgame"] and not b["wide_endgame"] and b["beam_width"]==80
    report={}
    ds=[]
    for task in START:
        base,linear=[[g for g in rows if g["task"]==task and g["arm"]==a] for a in ("base","linear")]
        delta=[]
        for a,b in zip(base,linear,strict=True):
            assert a["seed"]==b["seed"] and a["turns"][0]["before"]==b["turns"][0]["before"]
            assert [t["inputs"] for t in a["roll_in"]]==[t["inputs"] for t in b["roll_in"]]
            delta.append(ex.objective(b)-ex.objective(a))
        ds.append(delta)
        report[task]=dict(paired=ex.paired_stats(delta),delta=delta)
        for arm,group in [("base",base),("linear",linear)]:
            turns=[t for g in group for t in g["turns"]]
            stats=ex.group_stats(group,100,task)
            stats.update(switches=sum(bool((t.get("rerank") or {}).get("chosen_rank")) for t in turns),
                         locks=len(turns),median_peak_rss_kib=median(g["peak_rss_kib"] for g in group),
                         mlp=sum(p["mlp_evals"] for t in turns for c in t["performance"]["searches"] for p in c["phases"]))
            report[task][arm]=stats
    report["pooled"]=dict(mean=mean(map(mean,ds)),interval=ex.intervals(ds))
    if scratch=="audit":
        assert json.loads((DATA/"games_summary.json").read_text())==json.loads(json.dumps(report))
    else:
        ex.save(DATA/"games_summary.json",report)
    print(report["pooled"])


if __name__=="__main__":
    games(sys.argv[1])
