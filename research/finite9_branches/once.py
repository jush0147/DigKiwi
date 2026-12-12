"""Attribution on the same suffixes: force the search variant for one lock only."""
from cohort import ex,DATA,Path,sys,trajectory_queue,cost,gzip,json,audit_game
from evaluate import save

NAMES={"reserve":"once_main","world_reserve":"once_world"}


def once(scratch):
    original=ex.load(DATA/"replay.jsonl.gz")
    pairs=list(zip(original[::2],original[1::2],strict=True))
    path=DATA/"once.jsonl.gz"
    if scratch!="audit":
        folder=Path(scratch)/"once"
        folder.mkdir(exist_ok=True,parents=True)
        def worker(i):
            _,g=pairs[i]
            row=ex.call("game",["--9l-diversity",g["task"],g["seed"],NAMES[g["variant"]],g["suffix"],g["lock"]])
            row.update(suffix=g["suffix"],lock=g["lock"])
            audit_game(row)
            ex.save(folder/f"{i}.json",row)
        ex.execute(range(4),worker,4)
        cpu=sum(json.loads((folder/f"{i}.json").read_text())["cpu_ticks"] for i in range(4))/100
        print("pilot",cpu,flush=True)
        assert cpu<=32
        ex.execute(range(4,len(pairs)),worker,4)
        with gzip.open(path,"wt") as f:
            for i in range(len(pairs)):
                print(json.dumps(json.loads((folder/f"{i}.json").read_text()),separators=(",",":")),file=f)
    rows=ex.load(path)
    results={}
    for (base,g),r in zip(pairs,rows,strict=True):
        audit_game(r)
        assert all(r[k]==g[k] for k in ("task","seed","suffix","lock"))
        assert r["variant"]==NAMES[g["variant"]]
        assert r["finish"]=="finished"
        stream=trajectory_queue(base["turns"])
        for idx,c in trajectory_queue(r["turns"]).items():
            assert stream.setdefault(idx,c)==c
        for i,t in enumerate(r["turns"],1):
            b=t["performance"]["searches"][0]["branches"]
            assert b["stratify_reserve"]==b["stratify_rem_g"]==(i==r["lock"] and r["variant"]=="once_main")
            if i!=r["lock"] or r["variant"]!="once_world":
                assert b["world_promotions"]==0
            if i<=r["lock"]:
                assert all(t[k]==g["turns"][i-1][k] for k in ("inputs","before","after_empty_hold"))
        v=results.setdefault(r["variant"],dict(delta=[],different_from_full=0))
        v["delta"].append(cost(r)-cost(base))
        v["different_from_full"]+=int([t["inputs"] for t in r["turns"]]!=[t["inputs"] for t in g["turns"]])
    for v in results.values():
        v["paired"]=ex.paired_stats(v["delta"])
    results["cpu"]=sum(r["cpu_ticks"] for r in rows)/100
    print(results)
    save("once",results,scratch=="audit")


if __name__=="__main__":
    once(sys.argv[1])
