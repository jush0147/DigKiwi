"""Post-hoc ablation: stop after first rerank and restore BC-4."""
from play import DATA, MODELS, FILE, CASES, Path, audit, ex, json, sys, checksum, gzip, stats, mean


def main(scratch):
    rows=ex.load(FILE)
    base=[g for g in rows if g["arm"]=="base"]
    recurrent=[g for g in rows if g["arm"]=="preference"]
    def switches(g):
        return [i for i,t in enumerate(g["turns"]) if (t.get("rerank") or {}).get("chosen_rank")]
    multi=[g for g in recurrent if len(switches(g))>1]
    assert len(multi)==19
    head=DATA/"once.json"
    expected=dict(json.loads(MODELS["preference"].read_text()),max_switches=1)
    archive=DATA/"once.jsonl.gz"
    if scratch!="audit":
        ex.save(head,expected)
        folder=Path(scratch)/"once"
        folder.mkdir(exist_ok=True,parents=True)
        def worker(g):
            r=ex.call("game",["--rank-play",g["task"],g["seed"],"screen",head.relative_to(ex.ROOT)])
            audit(r,"once")
            r.update(arm="once",sha=checksum(head))
            ex.save(folder/str(g["seed"]),r)
        ex.execute(multi[:4],worker,4)
        cpu=sum(json.loads((folder/str(g["seed"])).read_text())["cpu_ticks"] for g in multi[:4])/100
        print("pilot",cpu,flush=True)
        assert cpu<=32
        ex.execute(multi[4:],worker,4)
        with gzip.open(archive,"wt") as f:
            for g in multi:
                print(json.dumps(json.loads((folder/str(g["seed"])).read_text()),separators=(",",":")),file=f)
    assert json.loads(head.read_text())==expected
    replay=ex.load(archive)
    assert [r["seed"] for r in replay]==[g["seed"] for g in multi]
    by_seed={r["seed"]:r for r in replay}
    one=[]
    for g in recurrent:
        r=by_seed.get(g["seed"],g)
        assert switches(r)==switches(g)[:1]
        if r is not g:
            audit(r,"once")
            assert r["sha"]==checksum(head)
            j=switches(g)[1]
            for t,u in zip(g["turns"][:j+1],r["turns"][:j+1],strict=True):
                assert t["before"]==u["before"]
                if t is not g["turns"][j]:
                    assert t["inputs"]==u["inputs"]
        one.append(r)
    info=dict(extra_cpu=sum(g["cpu_ticks"] for g in replay)/100,
              average=mean(map(ex.objective,one)),left14=sum(ex.objective(g)<=14 for g in one))
    for k,ref in [("base",base),("recurrent",recurrent)]:
        groups=[[ex.objective(u)-ex.objective(v) for u,v in zip(one,ref,strict=True) if u["task"]==t]
                for t in ("fresh9","cap9")]
        info[k]=dict(paired=ex.paired_stats(sum(groups,[])),ci=ex.intervals(groups))
    print(info)
    if scratch=="audit":
        assert info==json.loads((DATA/"once_report.json").read_text())
    else:
        ex.save(DATA/"once_report.json",info)


if __name__=="__main__":
    main(sys.argv[1])
