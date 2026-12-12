"""Collect four visible-seeded simulations per candidate and freeze actions."""
import gzip
import json
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
DATA=HERE/"data"
sys.path.insert(0,str(HERE.parent/"finite9_pool"))
from pool9 import ex
from online import select
from parity import expected

JOBS=[(t,start+i) for i in range(8) for t,start in (("fresh9",11026913701),("cap9",11061874021))]
ex.PLAN.update(order_seed=73881,budget={"game":{"cpu":25,"wall":75},"collect":{"cpu":70,"wall":155}})


def batch(mode,scratch):
    path=DATA/(mode+".jsonl.gz")
    n=1 if mode=="first-actual" else 4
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
        assert cpu<=180
        ex.execute(JOBS[4:],worker,4)
        with gzip.open(path,"wt") as f:
            for _,s in JOBS:
                print(json.dumps(json.loads((out/f"{s}.json").read_text()),separators=(",",":")),file=f)
    rows=ex.load(path)
    for r,job in zip(rows,JOBS,strict=True):
        assert (r["task"],r["seed"])==job and len(r["labels"]) in ((0,2,3) if mode=="prune-first" else (3,)) and not r["prefix"]
        ex.audit_labels(r,n)
        for l in r["labels"]:
            seeds=expected(r["observation"]["current_and_next_five"]) if n==4 else [None]
            assert [f["suffix_seed"] for f in l["rollouts"]]==seeds
    print(mode,"cpu",sum(r["cpu_ticks"] for r in rows)/100)
    return rows


if __name__=="__main__":
    batch(*sys.argv[1:])
