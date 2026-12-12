"""One frozen 40-source comparison. Interleave all three arms."""
from common import DATA,IM,CASES,ARMS,audit,checksum,ex,Path,json,sys,stats
import gzip
from statistics import mean

MODELS={"base":ex.ROOT/"models/spatial_bc4.txt","uniform":IM/"data/uniform.json",
        "preference":DATA/"preference.json"}
JOBS=[(t,s,a) for t,s in CASES for a in ARMS]
FILE=DATA/"games.jsonl.gz"


def run(scratch):
    out=Path(scratch)/"games"
    out.mkdir(parents=True,exist_ok=True)
    def worker(job):
        t,s,a=job
        dest=out/f"{s}_{a}.json"
        if not dest.exists():
            g=ex.call("game",["--rank-play",t,s,"screen","base" if a=="base" else MODELS[a].relative_to(ex.ROOT)])
            audit(g,a)
            g.update(arm=a,sha=checksum(MODELS[a]))
            ex.save(dest,g)
        assert json.loads(dest.read_text())["sha"]==checksum(MODELS[a])
    ex.execute(JOBS[:12],worker,4)
    cpu=sum(json.loads((out/f"{s}_{a}.json").read_text())["cpu_ticks"] for t,s,a in JOBS[:12])/100
    print("pilot",cpu,flush=True)
    assert cpu<=96
    ex.execute(JOBS[12:],worker,4)
    with gzip.open(FILE,"wt") as f:
        for t,s,a in JOBS:
            print(json.dumps(json.loads((out/f"{s}_{a}.json").read_text()),separators=(",",":")),file=f)


if __name__=="__main__":
    run(sys.argv[1])
