"""Post hoc diagnostics only. No import from here in the policy."""
from fractions import Fraction
from window import HERE, DATA, Counter, json, ex, prefix, sys


def probability(c,empty):
    # One fixed root can cover at least its group of verified worlds.
    groups=Counter(prefix(w["route"],empty) for w in c["worlds"].values()
                   if w["status"]=="MATCH")
    n=len(c["worlds"])
    lo=max(groups.values(),default=0)
    hi=c["possible"]
    assert 0<=lo<=hi<=n
    return lo,hi,n


def summarize():
    games=[g for g in ex.load(HERE.parent/"finite9_stack_test/data/stack.jsonl.gz")
           if g["arm"]=="base"]
    prior=ex.load(HERE.parent/"finite9_cert/data/development.jsonl.gz")
    records=ex.load(DATA/"window.jsonl.gz")
    assert len(records)==120
    result={}
    for g in (5,4):
        counts=Counter()
        reasons=Counter()
        low=high=Fraction()
        gaps=[]
        for game,old,r in zip(games,prior,records,strict=True):
            assert r["seed"]==old["seed"]==game["seed"]
            base=next(c for c in old["checks"] if c["g"]==g)
            u=base["observed"]
            counts["prior_gap"]+=u-base["lower"]
            c=next((c for c in r["checks"] if c["g"]==g),None)
            if not c:
                counts["public_gap"]+=u-base["lower"]
                counts["actual_gap"]+=u-base["lower"]
                continue
            i=c["prefix"]
            t=game["turns"][i]
            assert t["before"]["hold"] is not None and c["budget"]==7
            a,b,n=probability(c,False)
            low+=Fraction(a,n)
            high+=Fraction(b,n)
            counts["tested"]+=1
            counts[c["status"]]+=1
            counts["singleton"]+=n==1
            counts["singleton_shared"]+=n==1 and c["status"]=="shared"
            counts["certain_failure"]+=b==0
            counts["exact"]+=a==b
            counts["exact_mixed"]+=0<a==b<n
            counts["shared_different_routes"]+=c["status"]=="shared" and len({str(v) for v in c["branches"].values()})>1
            counts["public_gap"]+=u-c["lower"]
            counts["observed_success"]+=u<=7
            reasons.update(w.get("reason","MATCH") for w in c["worlds"].values())
            counts["nodes"]+=sum(w["nodes"] for w in c["worlds"].values())
            # Only after the full decision table is frozen, recover which
            # scenario happened to occur on this particular baseline replay.
            tail=game["turns"][i+1]["before"]["current_and_next_five"][-1]
            w=c["worlds"][tail]
            assert w["lower"]<=u
            counts["actual_gap"]+=u-w["lower"]
            if w["status"]=="MATCH" and u>w["lower"]:
                gaps.append([r["seed"],c["status"],u,w["lower"],a,b,n])
        result[str(g)]=dict(counts=dict(counts),worlds=dict(reasons),gaps=gaps,
                            mean_bounds=[float(x/counts["tested"]) for x in (low,high)])
    for key in ("baseline","previous","played"):
        result[key]=dict(sorted(Counter(r[key] for r in records).items()))
    result["changes"]=[[r["seed"],r["previous"],r["played"]] for r in records if r["previous"]!=r["played"]]
    result["handoff"]=dict(Counter(r.get("handoff",0) for r in records))
    return result


if __name__=="__main__":
    s=json.dumps(summarize(),indent=2)+"\n"
    print(s)
    f=DATA/"summary.json"
    if sys.argv[1]=="write":
        f.write_text(s)
    else:
        assert s==f.read_text()
