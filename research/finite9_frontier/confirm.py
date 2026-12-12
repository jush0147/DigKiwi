"""Offline validation only. Environment-keyed suffixes cannot select actions."""
from collect import batch, DATA, ex, gzip, json, sys
from statistics import mean


def run(mode):
    raw=batch("merge-first","audit")
    frozen=json.loads((DATA/"choices.json").read_text())["records"]["hold"]
    # All switches of the full model. No selection on external scores.
    pairs=[(r,f["rank"],2048) for r,f in zip(raw,frozen,strict=True) if f["rank"]]
    assert len(pairs)==6
    path=DATA/"confirm.jsonl.gz"
    if mode=="run":
        ex.PLAN["budget"]["collect"]={"cpu":90,"wall":240}
        results={}
        def worker(i):
            r,k,o=pairs[i]
            results[i]=ex.call("collect",["--9l-label-context",r["task"],r["seed"],"actual",1,8,k,o])
        ex.execute(range(len(pairs)),worker,4)
        with gzip.open(path,"wt") as f:
            for i in range(len(pairs)):
                print(json.dumps(results[i],separators=(",",":")),file=f)
    rows=ex.load(path)
    used={f["suffix_seed"] for r in raw for f in r["labels"][0]["rollouts"]}
    deltas={}
    for (r,k,o),a in zip(pairs,rows,strict=True):
        assert (a["validation_rank"],a["world_offset"])==(k,o)
        assert r["seed"]==a["seed"] and r["observation"]==a["observation"] and not a["prefix"]
        ex.audit_labels(a,8)
        for j,l in zip([0,k],a["labels"],strict=True):
            assert l["inputs"]==r["labels"][j]["inputs"]
        x,y=a["labels"]
        for f in x["rollouts"]:
            assert f["suffix_seed"] is not None and f["suffix_seed"] not in used
            used.add(f["suffix_seed"])
        deltas.setdefault(a["seed"],[]).extend(v-u for u,v in zip(x["costs"],y["costs"],strict=True))
    print("cpu",sum(a["cpu_ticks"] for a in rows)/100)
    for seed,d in deltas.items():
        print(seed,d,mean(d),ex.intervals([d]))


if __name__=="__main__":
    run(sys.argv[1])
