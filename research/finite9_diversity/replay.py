"""Execute the frozen selector and verify all its moves against held-out arms."""
from analyze import DATA,ex,json,sys,entry,collect,split,paired,summarize
from collect9 import Path,gzip,TEST,audit

def paired_games(scratch,name,cases,rule):
    path=DATA/(name+".jsonl.gz")
    jobs=[(t,s,k) for t,s in cases for k in ("base","entrance")]
    if scratch!="audit":
        out=Path(scratch)/name
        out.mkdir(exist_ok=True,parents=True)
        def worker(job):
            t,s,k=job
            row=ex.call("game",["--9l-diversity",t,s,k,"actual"])
            audit(dict(row,variant=rule[entry(row)] if k=="entrance" else k))
            ex.save(out/f"{s}_{k}.json",row)
        ex.execute(jobs[:8],worker,4)
        cpu=sum(json.loads((out/f"{s}_{k}.json").read_text())["cpu_ticks"] for t,s,k in jobs[:8])/100
        print("pilot CPU",cpu,flush=True)
        assert cpu<=64
        ex.execute(jobs[8:],worker,4)
        with gzip.open(path,"wt") as f:
            for t,s,k in jobs:
                print(json.dumps(json.loads((out/f"{s}_{k}.json").read_text()),separators=(",",":")),file=f)
    rows=ex.load(path)
    return rows,jobs


def main(scratch):
    rule=json.loads((DATA/"frozen.json").read_text())["rule"]
    assert rule=={"empty":"known80","stack":"two"}
    groups=split(collect("test","audit"))
    rows,jobs=paired_games(scratch,"native",TEST,rule)
    for i,(r,job) in enumerate(zip(rows,jobs,strict=True)):
        assert (r["task"],r["seed"],r["variant"])==job
        k=rule[entry(r)] if job[2]=="entrance" else "base"
        audit(dict(r,variant=k))
        g=groups[k][i//2]
        assert r["finish"]==g["finish"]
        for u,v in zip(r["roll_in"]+r["turns"],g["roll_in"]+g["turns"],strict=True):
            assert all(u[key]==v[key] for key in ("before","after_empty_hold","inputs","nodes","lines","dug","added","ordinary_cells_after"))
    b,e=rows[::2],rows[1::2]
    report=dict(base=summarize(b),entrance=summarize(e),comparison=paired(e,b))
    print("ratio",report["comparison"]["cpu_ratio"])
    if scratch=="audit":
        assert json.loads((DATA/"native.json").read_text())==json.loads(json.dumps(report))
    else:
        ex.save(DATA/"native.json",report)

if __name__=="__main__":
    main(sys.argv[1])
