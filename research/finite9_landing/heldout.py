"""Frozen online gate. Evaluate the two potential outcomes and verify Rust parity."""
from fit import event,save
from landing import VALID,DATA,ex,run,sys,json,pairs
from analyze_duel import stats
from math import isclose

def score(w,x):
    return sum(a*b for a,b in zip(w,x,strict=True))

def evaluate(out):
    weights={k:json.loads((DATA/name).read_text()) for k,name in
             (("model","weights.json"),("expanded","expanded.json"))}
    rows=run("valid",[(t,s,a,0,0) for t,s in VALID for a in ("base","always")],out)
    base,alt=rows[::2],rows[1::2]
    events=[]
    chosen={k:[] for k in weights}
    for i,(x,y) in enumerate(pairs(rows)):
        r=event(x,y)
        for k,w in weights.items():
            take=False
            if r:
                r[k]=score(w,r["diff"])
                take=r[k]<0
            chosen[k].append(y if take else x)
        if r:
            r["i"]=i
            events.append(r)
    # Only a single branch point. With no more choices after it, each path is
    # exactly the recorded default or the recorded unconditional alternative.
    jobs=[(r["task"],r["seed"],k,0,0) for r in events[:4] for k in weights]
    check=run("parity",jobs,out)
    for g in check:
        r=next(e for e in events if e["seed"]==g["seed"])
        k=g["arm"]
        decision=g["turns"][r["lock"]-1]["placement"]
        assert isclose(decision["prediction"],r[k],abs_tol=1e-10)
        assert decision["take"]==(r[k]<0)
        ref=chosen[k][r["i"]]
        for t,u in zip(g["turns"],ref["turns"],strict=True):
            assert all(t[f]==u[f] for f in ("before","inputs","after_empty_hold","lines","dug"))
    report=dict(base=stats(base),always=stats(alt),events=events)
    for k,games in dict(always=alt,**chosen).items():
        ds=[ex.objective(g)-ex.objective(x) for g,x in zip(games,base,strict=True)]
        if k!="always":
            s=stats(games)
            # The chooser runs both proposals before deciding, so timing a
            # stitched trajectory would undercharge rejected alternatives.
            for field in ("cpu","nodes","peak_kib"):
                s.pop(field)
            report[k]=s
        summary=report[k]
        summary.update(paired=ex.paired_stats(ds),delta=ds,
                       accepted=sum(g is alt[i] for i,g in enumerate(games) if i in {e["i"] for e in events}))
        if k!="always":
            summary["vs_always"]=ex.paired_stats([ex.objective(g)-ex.objective(y) for g,y in zip(games,alt,strict=True)])
            summary["live_subset"]=stats([g for g in check if g["arm"]==k]) if check else None
        print(k,summary,flush=True)
    save("heldout",report,out)

if __name__=="__main__":
    evaluate(sys.argv[1])
