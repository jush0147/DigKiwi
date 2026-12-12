"""Preassigned entrances and paired suffixes. Only the visible BC-4 action selects the opposite arm."""
from pathlib import Path
import sys,json,gzip
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"finite9_branches"))
from cohort import ex,checksum,audit_game,trajectory_queue
DATA=HERE/"data"
CASES=[(t,s+i) for i in range(8) for t,s in (("fresh9",12814732001),("cap9",12864928001))]
N=6
def suffix(i,j):
    return 813946001+i*100+j

def play(out,job):
    i,j,a=job
    path=out/f"{i}-{j}-{a}.json"
    t,s=CASES[i]
    if not path.exists():
        row=ex.call("game",["--9l-diversity",t,s,a,suffix(i,j)])
        audit_game(row)
        row["suffix"]=suffix(i,j)
        ex.save(path,row)
    return json.loads(path.read_text())

def collect(out,stage):
    assert checksum(ex.ROOT/"models/spatial_bc4.txt")==ex.PLAN["bc4_sha256"]
    out.mkdir(exist_ok=True,parents=True)
    def batch(jobs):
        ex.execute(jobs,lambda job: play(out,job),4)
        cpu=sum(play(out,k)["cpu_ticks"] for k in jobs)/100
        print("batch",len(jobs),cpu,flush=True)
        assert cpu<=8*len(jobs)
    initial=[(i,0,"base") for i in range(len(CASES))]
    batch(initial[:4])
    batch(initial[4:])
    if stage=="start":
        return
    jobs=[]
    for i,k in enumerate(initial):
        turn=play(out,k)["turns"][0]
        obs=turn["before"]
        if (obs["hold"] or obs["current_and_next_five"][1])==obs["current_and_next_five"][0]:
            raise ValueError("equivalent pieces in fixed cohort")
        alt="only_current" if "Hold" in turn["inputs"] else "only_hold"
        jobs.extend((i,j,a) for j in range(N) for a in ("base",alt))
    batch(jobs[1::2][:4])
    for j in range(N):
        batch([k for k in jobs if k[1]==j])
    with gzip.open(DATA/"games.jsonl.gz","wt") as f:
        for k in jobs:
            print(json.dumps(play(out,k),separators=(",",":")),file=f)
    ex.save(DATA/"entrances.json",[play(out,k)["turns"][0]["before"] for k in initial])

if __name__=="__main__":
    collect(Path(sys.argv[1]),sys.argv[2])
