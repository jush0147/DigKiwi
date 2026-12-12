"""Verify visible-only sampling and compare forced-first vs native BC-4."""
from online import JOBS,batch,select,DATA,Path,sys,json,gzip,ex


def expected(preview):
    assert len(preview)==6
    k=0x7d50d9ea1764c803
    for piece in preview:
        k=k*7+"IOTSZJL".index(piece)
    return [((k*0x9e3779b97f4a7c15)^(j*0xbf58476d1ce4e5b9))%2**64 for j in range(1,5)]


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
    screen=batch("audit","blind-first")
    actual=batch("audit","first-actual")
    frozen=json.loads((DATA/"online_choices.json").read_text())
    for g,r,a in zip(baseline,screen,actual,strict=True):
        ex.audited_game(g)
        assert g["seed"]==r["seed"]==a["seed"] and g["task"]==r["task"]==a["task"]
        assert frozen[str(g["seed"])]==select(r["labels"])
        for l in r["labels"]:
            assert [f["suffix_seed"] for f in l["rollouts"]]==expected(r["observation"]["current_and_next_five"])
        first=a["labels"][0]["rollouts"][0]
        assert first["finish"]==g["finish"]
        for u,v in zip(g["turns"],first["turns"],strict=True):
            for k in ["before","after_empty_hold","inputs","lines","dug","added","ordinary_cells_after"]:
                assert u[k]==v[k]
    print("Native parity",len(baseline),"games, CPU",sum(g["cpu_ticks"] for g in baseline)/100)


if __name__=="__main__":
    parity(sys.argv[1])
