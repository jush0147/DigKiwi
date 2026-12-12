"""Check every apparent external gain with eight new common suffixes."""
from pool9 import json,DATA,ex,Path,gzip,compact,sys
from statistics import mean

ex.PLAN["budget"]["repeat"]={"cpu":85,"wall":190}


def run(scratch):
    test=json.loads((DATA/"external.json").read_text())
    cases={r["seed"]:r for r in test if min(c["average"] for c in r["candidates"])<=-0.5}
    path=DATA/"confirmation.jsonl.gz"
    if scratch!="audit":
        out=Path(scratch)
        out.mkdir(exist_ok=True,parents=True)
        def worker(s):
            dest=out/f"{s}.json"
            if not dest.exists():
                r=ex.call("repeat",["--rank-collect",cases[s]["task"],s,8,"repeat-top"])
                ex.audit_labels(r,8)
                ex.save(dest,r)
        ex.execute(sorted(cases),worker,4)
        with gzip.open(path,"wt") as f:
            for s in sorted(cases):
                print(json.dumps(json.loads((out/f"{s}.json").read_text()),separators=(",",":")),file=f)
    old={v for r in test+json.loads((DATA/"train.json").read_text()) for v in r["worlds"]}
    raw=ex.load(path)
    results=[]
    for s,r in zip(sorted(cases),raw,strict=True):
        a,b=cases[s],compact(r,"repeat")
        assert all(a[k]==b[k] for k in ["seed","task","observation","lock"])
        assert not old.intersection(b["worlds"]) and len(set(b["worlds"]))==8
        old.update(b["worlds"])
        best=min(range(3),key=lambda i:a["candidates"][i]["average"])
        for i,(u,v) in enumerate(zip(a["candidates"],b["candidates"],strict=True)):
            assert all(u[k]==v[k] for k in ["inputs","features","rating"])
            if u["average"]<=-0.5:
                results.append(dict(seed=s,rank=i,selected=i==best,screen=u["average"],
                                   confirmation=v["average"],paired=ex.paired_stats(v["delta"]),delta=v["delta"]))
    selected=[x for x in results if x["selected"]]
    report=dict(cpu=sum(r["cpu_ticks"] for r in raw)/100,offers=results,
                selected_screen=mean(x["screen"] for x in selected),
                selected_confirmation=mean(x["confirmation"] for x in selected),
                complete=sum(f["finish"]=="finished" for r in raw for l in r["labels"] for f in l["rollouts"]))
    print(report)
    if scratch=="audit":
        assert json.loads((DATA/"confirmation.json").read_text())==report
    else:
        ex.save(DATA/"confirmation.json",report)


if __name__=="__main__":
    run(sys.argv[1])
