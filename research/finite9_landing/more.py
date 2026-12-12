from fit import event,train,sys,DATA,json,run,pairs,check_pair,ex,save
from landing import HERE,VALID

def expand(out):
    archive=HERE.parent/"finite9_duel/data"
    seeds=[r["seed"] for r in json.loads((archive/"summary.json").read_text())["events"]
           if r["kind"]=="placement" and "d" in r]
    base=[g for g in ex.load(archive/"original.jsonl.gz") if g["seed"] in seeds and g["variant"]=="base"]
    assert len(base)==5
    base.extend([g for g in ex.load(HERE.parent/"finite9_branches/data/sampled.jsonl.gz") if g["variant"]=="base"][:24])
    assert not {g["seed"] for g in base}&{s for t,s in VALID}
    alt=run("more",[(g["task"],g["seed"],"always",0,0) for g in base],out)
    candidates=[(i,r) for i,(x,y) in enumerate(zip(base,alt,strict=True)) if (r:=event(x,y))]
    print("additional",len(candidates),flush=True)
    assert [i for i,_ in candidates[:5]]==list(range(5))
    subset=candidates[:13]
    jobs=[(r["task"],r["seed"],a,1037215001+10*i+j,r["lock"])
          for i,r in subset[5:] for j in range(2) for a in ("base","once_plain160")]
    extra=run("more_labels",jobs,out)
    archived=ex.load(archive/"paired.jsonl.gz")
    for i,r in subset:
        games=[g for g in (archived if i<5 else extra) if g["seed"]==r["seed"]][:4]
        assert len(games)==4
        for x,y in pairs(games):
            l=check_pair(x,y)
            assert l==r["lock"]
            for g,ref in zip([x,y],[base[i],alt[i]],strict=True):
                for a,b in zip(g["turns"][:l],ref["turns"][:l],strict=True):
                    assert a["before"]==b["before"] and a["inputs"]==b["inputs"]
            r["delta"].append(ex.objective(y)-ex.objective(x))
    rows=json.loads((DATA/"fit.json").read_text())["events"]+[r for _,r in subset]
    assert len(set(r["seed"] for r in rows))==len(rows)
    train(out,rows)

if __name__=="__main__":
    expand(sys.argv[1])
