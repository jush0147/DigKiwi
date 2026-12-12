from two import DATA, ex, json, Counter, sys, select


def summarize(group):
    rs=ex.load(DATA/(group+".jsonl.gz"))
    retries=ex.load(DATA/("retry_"+group+".jsonl.gz"))
    assert [r["seed"] for r in rs]==[r["seed"] for r in retries]
    counts=Counter()
    changes=[]
    losses=[]
    distribution={}
    for r,t in zip(rs,retries):
        n=r["n"]
        m=len(t["tree"])
        assert r["lo"]<=m<=r["hi"]<=n
        assert len(select(t["tree"]))==m
        counts["games"]+=1
        counts["pairs"]+=n
        counts["excluded"]+=r["hi"]==0
        counts["exact"]+=m==r["hi"]
        counts["partial_exact"]+=0<m==r["hi"]<n
        counts["initial_full"]+=r["lo"]==n
        counts["full"]+=m==n
        counts["forced"]+="forced" in r
        counts["optimal_first"]+=r.get("flo",-1)==r["hi"]
        counts["nodes"]+=sum(r[k]["stats"]["nodes"] for k in ("free","forced") if k in r)
        counts["limit"]+=sum(r[k]["stop"]=="limit" for k in ("free","forced") if k in r)
        counts["observed_success"]+=r["baseline"]-r["prefix"]<=8
        if m>r.get("fhi",n):
            losses.append([r["seed"],r["flo"],r["fhi"],m,r["hi"],n])
        if t["played"]!=r["baseline"]:
            changes.append([r["seed"],r["baseline"],r["played"],t["played"]])
        for k,v in [("base",r["baseline"]),("first",r["played"]),("retry",t["played"])]:
            distribution.setdefault(r["task"]+"_"+k,Counter())[v]+=1
    return dict(counts=counts,losses=losses,changes=changes,distribution=distribution,
                totals={k:sum(x*n for x,n in c.items()) for k,c in distribution.items()})


if __name__=="__main__":
    text=json.dumps({k:summarize(k) for k in ("development","validation")},indent=2)+"\n"
    f=DATA/"summary.json"
    if sys.argv[1]=="write":
        f.write_text(text)
    else:
        assert f.read_text()==text
    print(text)
