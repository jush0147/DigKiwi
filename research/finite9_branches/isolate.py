"""Replay one missing arm on three historical cohorts, including the repeat suffix."""
from evaluate import compare,save
from cohort import DATA,HERE,ex,sys,Path,json,gzip,audit_game,trajectory_queue


def isolate(scratch):
    jobs=[]
    old=[]
    for tag in ("dev","repeat","test"):
        rows=ex.load(HERE.parent/f"finite9_diversity/data/{tag}.jsonl.gz")
        old.extend(rows)
        jobs.extend((tag,g["task"],g["seed"],g["suffix"]) for g in rows if g["variant"]=="base")
    path=DATA/"plain160.jsonl.gz"
    if scratch!="audit":
        out=Path(scratch)/"plain"
        out.mkdir(exist_ok=True,parents=True)
        def worker(job):
            tag,t,s,w=job
            file=out/f"{tag}_{s}.json"
            if not file.exists():
                g=ex.call("game",["--9l-diversity",t,s,"plain160",w])
                audit_game(g)
                g["suffix"]=w
                ex.save(file,g)
        ex.execute(jobs[:4],worker,4)
        cpu=sum(json.loads((out/f"{tag}_{s}.json").read_text())["cpu_ticks"] for tag,t,s,w in jobs[:4])/100
        print("pilot",cpu,flush=True)
        assert cpu<=32
        ex.execute(jobs[4:],worker,4)
        with gzip.open(path,"wt") as f:
            for tag,t,s,w in jobs:
                print(json.dumps(json.loads((out/f"{tag}_{s}.json").read_text()),separators=(",",":")),file=f)
    plain=ex.load(path)
    known=[g for g in old if g["variant"]=="known80"]
    strata=[g for g in old if g["variant"]=="strata160"]
    for job,g,r in zip(jobs,plain,known,strict=True):
        assert job[1:]==(g["task"],g["seed"],g["suffix"])
        audit_game(g)
        assert g["variant"]=="plain160" and g["turns"][0]["before"]==r["turns"][0]["before"]
        stream=trajectory_queue(r["turns"])
        for i,c in trajectory_queue(g["turns"]).items():
            assert stream.setdefault(i,c)==c
        for u in g["turns"]:
            b=u["performance"]["searches"][0]["branches"]
            assert b["beam_width"]==160 and not b["stratify_rem_g"] and not b["root_pimc_worlds"]
            assert not b["dedicated_endgame"] and not b["wide_endgame"]
    report={"cpu":sum(g["cpu_ticks"] for g in plain)/100}
    for k,a,b in [("width",plain,known),("strata",strata,plain)]:
        p=compare(a,b)
        report[k]=dict(events=p["events"],delta=sum(p["deltas"]),breakdown=p["breakdown"])
        print(k,report[k]["delta"],p["breakdown"])
    return report


if __name__=="__main__":
    save("isolate",isolate(sys.argv[1]),sys.argv[1]=="audit")
