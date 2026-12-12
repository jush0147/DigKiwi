"""Verify every cache hit, count saved operations and compare whole tasks."""
from collections import Counter
from statistics import mean
from native import parity
from batch import DATA, sys, json, batch, ex, select

FIELDS=("before","after_empty_hold","inputs","lines","dug","added","ordinary_cells_after")


def check_pair(full,cached):
    assert full["observation"]==cached["observation"]
    assert [t["inputs"] for t in full["roll_in"]]==[t["inputs"] for t in cached["roll_in"]]
    assert select(full["labels"])==select(cached["labels"])
    seen={}
    perf=Counter()
    for k,(l,m) in enumerate(zip(full["labels"],cached["labels"],strict=True)):
        for key in ("inputs","forecast_rating","features","costs"):
            assert l[key]==m[key]
        for w,(f,g) in enumerate(zip(l["rollouts"],m["rollouts"],strict=True)):
            assert f["finish"]==g["finish"] and f["suffix_seed"]==g["suffix_seed"]
            hits=[]
            for i,(x,y) in enumerate(zip(f["turns"],g["turns"],strict=True)):
                assert all(x[a]==y[a] for a in FIELDS)
                if i==0:
                    continue
                perf["searches"]+=1
                obs=json.dumps(y["before"],sort_keys=True)
                if obs in seen:
                    rank,world,inputs=seen[obs]
                    assert inputs==y["inputs"] and y["nodes"]==0
                    hits.append(i)
                    perf["hits"]+=1
                    perf["same_candidate" if rank==k else "other_candidate"]+=1
                    perf["same_world" if world==w else "other_world"]+=1
                else:
                    seen[obs]=k,w,y["inputs"]
                    assert x["nodes"]==y["nodes"]
                for name,t in (("raw",x),("cache",y)):
                    perf[name+"_nodes"]+=t["nodes"]
                    perf[name+"_mlp"]+=sum(p["mlp_evals"] for a in t["performance"]["searches"] for p in a["phases"])
            assert hits==g.get("cache_hits",[])
    return perf


def summarize():
    raw=batch("blind-first","audit")
    cached=batch("merge-first","audit")
    actual=batch("first-actual","audit")
    frozen=json.loads((DATA/"test_selection.json").read_text())
    perf=Counter()
    native=parity("audit")
    pruned=batch("prune-first","audit")
    prune_perf=Counter()
    records=[]
    for r,c,a,g,p in zip(raw,cached,actual,native,pruned,strict=True):
        first=a["labels"][0]["rollouts"][0]
        assert first["finish"]==g["finish"]
        for u,v in zip(g["turns"],first["turns"],strict=True):
            assert all(u[k]==v[k] for k in FIELDS)
        choice=frozen["3"]["choices"][str(r["seed"])]
        ids=choice["eligible"]
        assert p["observation"]==r["observation"]
        if len(ids)>1:
            prune_perf.update(check_pair(dict(r,labels=[r["labels"][i] for i in ids]),p))
            assert ids[select(p["labels"])]==choice["rank"]
        else:
            assert not p["labels"] and choice["rank"]==0
        stats=check_pair(r,c)
        perf.update(stats)
        assert r["seed"]==a["seed"] and r["observation"]==a["observation"]
        assert [t["inputs"] for t in r["roll_in"]]==[t["inputs"] for t in a["roll_in"]]
        for l,m in zip(r["labels"],a["labels"],strict=True):
            assert l["inputs"]==m["inputs"] and l["features"]==m["features"]
        ranks=dict(base=0,full=select(r["labels"]),cache=select(c["labels"]))
        for d in ("2","3"):
            ranks["skip"+d]=frozen[d]["choices"][str(r["seed"])]["rank"]
        rec=dict(task=r["task"],seed=r["seed"],ranks=ranks,searches=stats,
                 raw_cpu=r["cpu_ticks"]/100,cache_cpu=c["cpu_ticks"]/100)
        rec["scores"]={arm:a["labels"][idx]["costs"][0] for arm,idx in ranks.items()}
        rec["finish"]={arm:a["labels"][idx]["rollouts"][0]["finish"] for arm,idx in ranks.items()}
        rec["missed"]={}
        for d in ("2","3"):
            allowed=frozen[d]["choices"][str(r["seed"])]["eligible"]
            rec["missed"][d]=[m["costs"][0]-rec["scores"]["base"]
                              for i,m in enumerate(a["labels"]) if i not in allowed]
        rec["cpu"]={"base":g["cpu_ticks"]/100}
        for arm,row in [("full",r),("cache",c),("skip3",p)]:
            turns=a["labels"][ranks[arm]]["rollouts"][0]["turns"]
            rec["cpu"][arm]=row["cpu_ticks"]/100+sum(t["performance"]["cpu_ns"] for t in turns)/1e9
        records.append(rec)
    summary={}
    for arm in records[0]["scores"]:
        groups=[[r["scores"][arm]-r["scores"]["base"] for r in records if r["task"]==task]
                for task in ("fresh9","cap9")]
        scores=[r["scores"][arm] for r in records]
        summary[arm]=dict(average=mean(scores),distribution=dict(Counter(scores)),left14=sum(v<=14 for v in scores),
                         switches=sum(r["ranks"][arm]!=0 for r in records),changes=sum(r["ranks"][arm]!=r["ranks"]["full"] for r in records),
                         finish=dict(Counter(r["finish"][arm] for r in records)),paired=ex.paired_stats(sum(groups,[])),interval=ex.intervals(groups))
    cpu_ratio=sum(r["cache_cpu"] for r in records)/sum(r["raw_cpu"] for r in records)
    cpu={k:sum(r["cpu"][k] for r in records) for k in records[0]["cpu"]}
    missed={d:dict(Counter(v for r in records for v in r["missed"][d])) for d in ("2","3")}
    print(cpu,missed,perf,prune_perf)
    ex.save(DATA/"report.json",dict(cpu=cpu,missed=missed,prune_perf=prune_perf,summary=summary,perf=perf,cpu_ratio=cpu_ratio,records=records))


if __name__=="__main__":
    summarize()
