"""Summaries distinguish a fixed-deal bound from an executable legal suffix."""
from certify import DATA, ex, Counter, sys, json


def scores(records):
    out={}
    for k in ("baseline","played"):
        xs=[r[k] for r in records]
        out[k]=dict(n=len(xs),mean=sum(xs)/len(xs),distribution=dict(Counter(xs)),
                    left={i:sum(x<=i for x in xs) for i in (12,13,14)})
    d=[r["played"]-r["baseline"] for r in records]
    out["difference"]=dict(Counter(d))
    out["handoffs"]=dict(Counter(str(r["handoff"]) for r in records))
    assert max(d)<=0
    return out


def report():
    dev=ex.load(DATA/"development.jsonl.gz")
    test=ex.load(DATA/"heldout.jsonl.gz")
    assert len({r["seed"] for r in dev+test})==152
    levels={}
    for g in range(1,6):
        checks=[next(c for c in r["checks"] if c["g"]==g) for r in dev]
        levels[g]=dict(locked=sum(c["status"]=="MATCH" for c in checks),
                       baseline_tight=sum(c["lower"]==c["observed"] for c in checks),
                       improved=sum(c["status"]=="MATCH" and c["lower"]<c["observed"] for c in checks),
                       unknown=sum(c["status"]!="MATCH" and c["lower"]<c["observed"] for c in checks),
                       bound_gap=sum(c["observed"]-c["lower"] for c in checks),
                       counters={k:sum(c[k] for c in checks) for k in
                                 ("nodes","hits","dig_edges","prep_edges","blocked")},
                       reasons=dict(Counter(c.get("reason","match") for c in checks)))
    resources=ex.load(DATA/"base.jsonl.gz")
    return dict(development=scores(dev),levels=levels,heldout=scores(test),
                heldout_tasks={t:scores([r for r in test if r["task"]==t]) for t in ("fresh9","cap9")},
                base_cpu=sum(r["cpu_ticks"] for r in resources)/100,
                base_peak_kib=max(r["peak_rss_kib"] for r in resources),
                base_nodes=sum(t["nodes"] for r in resources for t in r["turns"]))


if __name__=="__main__":
    result=report()
    file=DATA/"summary.json"
    if sys.argv[1]=="audit":
        assert json.loads(file.read_text())==json.loads(json.dumps(result))
    else:
        ex.save(file,result)
    print(result)
