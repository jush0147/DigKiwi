from batch import JOBS,DATA,Path,sys,json,gzip,ex


def parity(scratch):
    archive=DATA/"parity.jsonl.gz"
    if scratch!="audit":
        folder=Path(scratch)
        folder.mkdir(exist_ok=True,parents=True)
        def worker(job):
            t,s=job
            file=folder/f"{s}.json"
            if not file.exists():
                row=ex.call("game",["--rank-play",t,s,"screen","base"])
                ex.audited_game(row)
                ex.save(file,row)
        ex.execute(JOBS,worker,4)
        with gzip.open(archive,"wt") as f:
            for _,s in JOBS:
                print(json.dumps(json.loads((folder/f"{s}.json").read_text()),separators=(",",":")),file=f)
    baseline=ex.load(archive)
    for g,job in zip(baseline,JOBS,strict=True):
        ex.audited_game(g)
        assert (g["task"],g["seed"])==job
    return baseline


if __name__=="__main__":
    parity(sys.argv[1])
