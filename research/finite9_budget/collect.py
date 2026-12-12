"""Collect eight shared visible-seeded futures or replay actual branches offline."""
import gzip
import json
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
DATA=HERE/"data"
sys.path.insert(0,str(HERE.parent/"finite9_pool"))
from pool9 import ex

JOBS=[(t,start+i) for i in range(6) for t,start in (("fresh9",11216923701),("cap9",11251864021))]
ex.PLAN.update(order_seed=73881,budget={"game":{"cpu":25,"wall":75},"collect":{"cpu":110,"wall":240}})


def batch(mode,scratch):
    path=DATA/(mode+".jsonl.gz")
    n=1 if mode=="first-actual" else 8
    if scratch!="audit":
        out=Path(scratch)/mode
        out.mkdir(exist_ok=True,parents=True)
        def worker(job):
            t,s=job
            file=out/f"{s}.json"
            if not file.exists():
                r=ex.call("collect",["--rank-collect",t,s,n,mode])
                assert (r["task"],r["seed"])==job and not r["prefix"]
                ex.audit_labels(r,n)
                ex.save(file,r)
        ex.execute(JOBS[:4],worker,4)
        cpu=sum(json.loads((out/f"{s}.json").read_text())["cpu_ticks"] for _,s in JOBS[:4])/100
        print("pilot cpu",cpu,flush=True)
        assert cpu<=310
        ex.execute(JOBS[4:],worker,4)
        with gzip.open(path,"wt") as f:
            for _,s in JOBS:
                print(json.dumps(json.loads((out/f"{s}.json").read_text()),separators=(",",":")),file=f)
    rows=ex.load(path)
    for r,job in zip(rows,JOBS,strict=True):
        assert (r["task"],r["seed"])==job and len(r["labels"])==3 and not r["prefix"]
        ex.audit_labels(r,n)
        for l in r["labels"]:
            seeds=expected(r["observation"]["current_and_next_five"]) if n==8 else [None]
            assert [f["suffix_seed"] for f in l["rollouts"]]==seeds
    print(mode,"cpu",sum(r["cpu_ticks"] for r in rows)/100)
    return rows


def expected(preview):
    assert len(preview)==6
    k=0x7d50d9ea1764c803
    for piece in preview:
        k=k*7+"IOTSZJL".index(piece)
    return [((k*0x9e3779b97f4a7c15)^(j*0xbf58476d1ce4e5b9))%2**64 for j in range(1,9)]


if __name__=="__main__":
    assert sys.argv[1] in ("merge-first","first-actual")
    batch(*sys.argv[1:])
