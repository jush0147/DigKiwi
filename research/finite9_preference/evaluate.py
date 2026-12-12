"""Audit held-out game traces and estimate paired changes across independent entrances."""
from play import DATA, FILE, JOBS, MODELS, CASES, ARMS, audit, checksum, ex, stats, mean, json, sys
from common import IM


def evaluate():
    rows=ex.load(FILE)
    train=ex.load(IM/"data/routes.jsonl.gz")
    old={g["seed"] for name in ("games","pure") for g in ex.load(IM/("data/"+name+".jsonl.gz"))}
    assert not ({p["seed"] for p in train}|old)&{s for t,s in CASES}
    assert checksum(MODELS["base"])==ex.PLAN["bc4_sha256"]
    arms={a:[] for a in ARMS}
    for g,job in zip(rows,JOBS,strict=True):
        a=g["arm"]
        assert (g["task"],g["seed"],a)==job and g["sha"]==checksum(MODELS[a])
        audit(g,a)
        arms[a].append(g)
        b=arms["base"][-1]
        assert [t["inputs"] for t in g["roll_in"]]==[t["inputs"] for t in b["roll_in"]]
        for u,v in zip(g["turns"],b["turns"]):
            assert u["before"]==v["before"]
            if (u.get("rerank") or {}).get("chosen_rank"):
                break
            assert u["inputs"]==v["inputs"]
    report={a:{task:stats([g for g in group if task=="all" or g["task"]==task])
               for task in ("all","fresh9","cap9")} for a,group in arms.items()}
    for a in arms:
        print(a,report[a]["all"])
    for a,b in [("uniform","base"),("preference","base"),("preference","uniform")]:
        pairs=list(zip(arms[a],arms[b],strict=True))
        ds=[[ex.objective(g)-ex.objective(h) for g,h in pairs if g["task"]==t] for t in ("fresh9","cap9")]
        diff=sum(ds,[])
        key=a+"_vs_"+b
        report[key]=dict(diff=diff,mean=mean(diff),ci=ex.intervals(ds),paired=ex.paired_stats(diff),
            different_inputs=sum([t["inputs"] for t in g["turns"]]!=[t["inputs"] for t in h["turns"]] for g,h in pairs))
        if all(g["finish"]=="finished" for pair in pairs for g in pair):
            def normal(g):
                return sum(t["lines"]-t["dug"] for t in g["turns"])
            lines=sum(normal(g)-normal(h) for g,h in pairs)
            left=sum(g["turns"][-1]["ordinary_cells_after"]-h["turns"][-1]["ordinary_cells_after"] for g,h in pairs)
            assert sum(diff)*4==10*lines+left
            report[key].update(normal_lines=lines,residue=left)
        print(key,report[key])
    if sys.argv[1]=="audit":
        assert json.loads((DATA/"report.json").read_text())==json.loads(json.dumps(report))
    else:
        ex.save(DATA/"report.json",report)


if __name__=="__main__":
    evaluate()
