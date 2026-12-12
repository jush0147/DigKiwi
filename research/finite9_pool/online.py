"""Freeze first actions using only simulated futures before testing the actual deal."""
import gzip
import json
from pathlib import Path
from statistics import mean
import sys
from pool9 import ex, DATA, compact, CASES

JOBS=[(t,start+i) for t,start in (("fresh9",10826391911),("cap9",10872961317)) for i in range(8)]
assert len(set(JOBS))==16 and not set(JOBS)&set(CASES)


def select(labels):
    # Order breaks ties toward the existing search.
    chosen=min(range(len(labels)),key=lambda k:sum(labels[k]["costs"]))
    improvement=sum(labels[0]["costs"])-sum(labels[chosen]["costs"])
    return chosen if improvement>=2 else 0


def batch(scratch,mode):
    path=DATA/(mode+".jsonl.gz")
    n=4 if mode=="blind-first" else 1
    if scratch!="audit":
        out=Path(scratch)/mode
        out.mkdir(parents=True,exist_ok=True)
        def worker(job):
            t,s=job
            dest=out/f"{s}.json"
            if not dest.exists():
                r=ex.call("collect",["--rank-collect",t,s,n,mode])
                assert r["seed"]==s and r["task"]==t and not r["prefix"]
                ex.audit_labels(r,n)
                ex.save(dest,r)
        ex.execute(JOBS,worker,4)
        with gzip.open(path,"wt") as f:
            for _,s in JOBS:
                print(json.dumps(json.loads((out/f"{s}.json").read_text()),separators=(",",":")),file=f)
    rows=ex.load(path)
    for r,job in zip(rows,JOBS,strict=True):
        assert (r["task"],r["seed"])==job and not r["prefix"] and len(r["labels"])==3
        ex.audit_labels(r,n)
    return rows


def run(scratch):
    screen=batch(scratch,"blind-first")
    choices={str(r["seed"]):select(r["labels"]) for r in screen}
    frozen=DATA/"online_choices.json"
    if scratch=="audit":
        assert json.loads(frozen.read_text())==choices
    else:
        ex.save(frozen,choices)
    print("Frozen",choices,flush=True)
    actual=batch(scratch,"first-actual")
    report=[]
    for r,a in zip(screen,actual,strict=True):
        assert r["observation"]==a["observation"]
        assert [t["inputs"] for t in r["roll_in"]]==[t["inputs"] for t in a["roll_in"]]
        for u,v in zip(r["labels"],a["labels"],strict=True):
            assert u["inputs"]==v["inputs"] and u["features"]==v["features"]
            assert v["rollouts"][0]["suffix_seed"] is None
        c=compact(r,"online")
        k=choices[str(r["seed"])]
        base,chosen=[a["labels"][i]["rollouts"][0] for i in (0,k)]
        x,y=[a["labels"][i]["costs"][0] for i in (0,k)]
        def ns(turns):
            return sum(t["performance"]["cpu_ns"] for t in turns)
        # Include the sampled continuations and the root decision. The
        # first action of each forced continuation has already been chosen.
        report.append(dict(seed=r["seed"],task=r["task"],rank=k,screen=c["candidates"][k]["average"],
                           delta=y-x,base=x,chosen=y,finish=[base["finish"],chosen["finish"]],
                           sample_cpu=r["cpu_ticks"]/100,
                           base_tail_ns=ns(base["turns"]),chosen_tail_ns=ns(chosen["turns"])))
    groups=[[r["delta"] for r in report if r["task"]==t] for t in ("fresh9","cap9")]
    result=dict(pairs=report,paired=ex.paired_stats(sum(groups,[])),interval=ex.intervals(groups),
                screen_cpu=sum(r["cpu_ticks"] for r in screen)/100,
                actual_all_cpu=sum(r["cpu_ticks"] for r in actual)/100)
    print(result["paired"],result["interval"])
    if scratch=="audit":
        assert json.loads((DATA/"online_summary.json").read_text())==result
    else:
        ex.save(DATA/"online_summary.json",result)


if __name__=="__main__":
    run(sys.argv[1])
