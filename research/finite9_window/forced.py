"""Offline first-action attribution at a fixed seven-lock deadline."""
from window import DATA, HERE, Checker, Counter, ex, gzip, json, prefix, solve, sys, tails, resource
from window_stats import probability


def diagnose(game,c,checker):
    t=game["turns"][c["prefix"]]
    before=t["before"]
    assert before["hold"] and not t["added"] and c["budget"]==7
    # No new garbage or empty hold: board and held piece are deterministic
    # consequences of the recorded first action. Never reuse its actual preview.
    after=game["turns"][c["prefix"]+1]["before"]
    assert after["garbage"]==c["g"]-t["dug"] and after["hold"]
    fixed={k:after[k] for k in ("board_bottom_up","deadline","garbage","hold")}
    worlds={}
    for p in tails(before):
        o=dict(fixed,current_and_next_five=before["current_and_next_five"][1:]+p)
        worlds[p]=solve(o,checker.realize,max_prep=6-o["garbage"])
    lo,hi,n=probability(c,False)
    flo=sum(w["status"]=="MATCH" for w in worlds.values())
    fhi=sum(w["lower"]<=6 for w in worlds.values())
    assert flo<=fhi<=hi
    candidates=Counter(prefix(w["route"],False) for w in c["worlds"].values()
                       if w["status"]=="MATCH")
    root=candidates.most_common(1)[0][0]
    return dict(seed=game["seed"],g=c["g"],original=t["inputs"],alternative=root,
                n=n,lo=lo,hi=hi,flo=flo,fhi=fhi,worlds=worlds)


def main(mode, cohort="development"):
    assert cohort in ("development","validation")
    resource.setrlimit(resource.RLIMIT_CPU,(300,305))
    resource.setrlimit(resource.RLIMIT_AS,(2<<30,2<<30))
    games=[g for g in ex.load(HERE.parent/"finite9_stack_test/data/stack.jsonl.gz")
           if g["arm"]=="base"]
    records=ex.load(DATA/"window.jsonl.gz")
    if cohort=="validation":
        games=ex.load(DATA/"base.jsonl.gz")
        records=ex.load(DATA/"validation.jsonl.gz")
    checker=Checker()
    rows=[]
    try:
        for game,r in zip(games,records,strict=True):
            assert game["seed"]==r["seed"]
            for c in r["checks"]:
                if probability(c,False)[0]:
                    d=diagnose(game,c,checker)
                    rows.append(d)
                    if d["lo"]>d["fhi"]:
                        print({k:v for k,v in d.items() if k!="worlds"},flush=True)
    finally:
        checker.close()
    path=DATA/("forced.jsonl.gz" if cohort=="development" else "forced_validation.jsonl.gz")
    if mode=="write":
        with gzip.open(path,"wt") as f:
            for r in rows:
                print(json.dumps(r,separators=(",",":")),file=f)
    else:
        assert ex.load(path)==json.loads(json.dumps(rows))
    print(Counter((d["g"],d["flo"]==d["hi"],d["lo"]>d["fhi"]) for d in rows))


if __name__=="__main__":
    main(*sys.argv[1:])
