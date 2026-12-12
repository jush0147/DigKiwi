"""Replicate both observed wins from their exact legal divergence points."""
from cohort import ex,DATA,Path,json,sys,check,trajectory_queue,cost,gzip
from evaluate import save


def run(scratch):
    cases=[]
    original={}
    for j,(tag,result,arm) in enumerate([("trial","report","reserve"),("sampled","sampled","world_reserve")]):
        events=json.loads((DATA/(result+".json")).read_text())[arm+"_vs_base"]["events"]
        [winner]=[e for e in events if e["delta"]<0]
        s,i=winner["seed"],winner["lock"]
        for g in ex.load(DATA/(tag+".jsonl.gz")):
            if g["seed"]==s:
                original[s,g["variant"]]=g
        for w in range(12):
            for k in ("base",arm):
                cases.append((s,k,i,71783091+16*j+w))
    file=DATA/"replay.jsonl.gz"
    def name(c):
        return f"{c[0]}_{c[1]}_{c[3]}.json"
    if scratch!="audit":
        out=Path(scratch)/"replay"
        out.mkdir(exist_ok=True,parents=True)
        def worker(c):
            s,k,i,w=c
            g=ex.call("game",["--9l-diversity",original[s,k]["task"],s,k,w,i])
            check(g)
            g.update(suffix=w,lock=i)
            ex.save(out/name(c),g)
        ex.execute(cases[:4],worker,4)
        cpu=sum(json.loads((out/name(c)).read_text())["cpu_ticks"] for c in cases[:4])/100
        print("pilot",cpu,flush=True)
        assert cpu<=32
        ex.execute(cases[4:],worker,4)
        with gzip.open(file,"wt") as f:
            for c in cases:
                print(json.dumps(json.loads((out/name(c)).read_text()),separators=(",",":")),file=f)
    results={}
    rows=ex.load(file)
    for g,c in zip(rows,cases,strict=True):
        check(g)
        s,k,i,w=c
        assert (g["seed"],g["variant"],g["lock"],g["suffix"])==c
        old=original[s,k]
        for t,u in zip(g["turns"][:i],old["turns"][:i],strict=True):
            assert t["before"]==u["before"] and t["inputs"]==u["inputs"]
        if k=="base":
            base=g
            stream=trajectory_queue(g["turns"])
        else:
            assert base["turns"][i-1]["before"]==g["turns"][i-1]["before"]
            for idx,p in trajectory_queue(g["turns"]).items():
                assert stream.setdefault(idx,p)==p
            results.setdefault(k,[]).append(cost(g)-cost(base))
    return dict(cpu=sum(r["cpu_ticks"] for r in rows)/100,
                finishes=sum(r["finish"]=="finished" for r in rows),
                comparisons={k:dict(delta=d,paired=ex.paired_stats(d)) for k,d in results.items()})


if __name__=="__main__":
    result=run(sys.argv[1])
    print(result)
    save("replay",result,sys.argv[1]=="audit")
