"""Verify paired entries, count repeated changes and compare tails."""
from games import DATA, ex, checksum, audit, CASES, ARMS, mean, median, Counter, json, sys


def stats(group):
    turns=[t for g in group for t in g["turns"]]
    costs=[ex.objective(g) for g in group]
    switches=[[i+1 for i,t in enumerate(g["turns"]) if (t.get("rerank") or {}).get("chosen_rank")]
              for g in group]
    cpu=sum(g["cpu_ticks"] for g in group)/100
    return dict(n=len(group),avg=mean(costs),median=median(costs),distribution=dict(Counter(costs)),
                finish=dict(Counter(g["finish"] for g in group)),
                left={str(i):sum(v<=i for v in costs) for i in (12,13,14)},
                cpu=cpu,cpu_per_game=cpu/len(group),ms_per_lock=cpu*1000/len(turns),
                nodes=sum(t["nodes"] for t in turns),
                mlp=sum(p["mlp_evals"] for t in turns for s in t["performance"]["searches"] for p in s["phases"]),
                max_rss_kib=max(g["peak_rss_kib"] for g in group),
                switches=sum(map(len,switches)),changed=sum(bool(v) for v in switches),
                multiple=sum(len(v)>1 for v in switches),
                by_visible=dict(Counter(t["before"]["garbage"] for t in turns if (t.get("rerank") or {}).get("chosen_rank"))))


def main(cases=CASES,models=ARMS,archive="games",file="report.json"):
    rows=ex.load(DATA/(archive+".jsonl.gz"))
    assert checksum(ex.ROOT/"models/spatial_bc4.txt")==ex.PLAN["bc4_sha256"]
    train=ex.load(DATA/"routes.jsonl.gz")
    assert not {p["seed"] for p in train}&{s for _,s in cases}
    arms={k:[] for k in models}
    for g,job in zip(rows,[(t,s,a) for t,s in cases for a in models],strict=True):
        a=g["arm"]
        assert (g["task"],g["seed"],a)==job
        model=ex.ROOT/"models/spatial_bc4.txt" if a=="base" else DATA/(a+".json")
        assert g["sha"]==checksum(model)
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
    for a,b in ([(a,"base") for a in models[1:]]+([("elite","uniform")] if "elite" in models else [("only","uniform")] if "uniform" in models else [])):
        pairs=list(zip(arms[a],arms[b],strict=True))
        ds=[[ex.objective(g)-ex.objective(h) for g,h in pairs if g["task"]==t] for t in ("fresh9","cap9")]
        diff=sum(ds,[])
        key=a+"_vs_"+b
        report[key]=dict(diff=diff,mean=mean(diff),ci=ex.intervals(ds),paired=ex.paired_stats(diff),
            different_inputs=sum([t["inputs"] for t in g["turns"]]!=[t["inputs"] for t in h["turns"]] for g,h in pairs))
        print(key,report[key])
    if sys.argv[1]=="audit":
        assert json.loads((DATA/file).read_text())==json.loads(json.dumps(report))
    else:
        ex.save(DATA/file,report)


if __name__=="__main__":
    main()
