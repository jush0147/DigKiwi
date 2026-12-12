"""Paired full-task validation. No training on the evaluation seeds."""
from routes import DATA, ex, Path, sys, json
from statistics import mean, median
import hashlib, gzip
from run import audit_game
from collections import Counter

START={"fresh9":11614325601,"cap9":11654962301}
CASES=[(t,s+i) for i in range(16) for t,s in START.items()]
ARMS=("base","uniform","elite")
ex.PLAN.update(order_seed=823604,budget={"game":{"cpu":25,"wall":90}})


def checksum(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def audit(g,a):
    audit_game(g)
    for t in g["turns"]:
        b=t["performance"]["searches"][0]["branches"]
        assert b["beam_width"]==80 and not b["wide_endgame"] and not b["dedicated_endgame"]
        d=t.get("rerank")
        if d:
            assert a!="base" and 1<=t["before"]["garbage"]<=9
            v=d["predicted_deltas"]
            assert 1<=len(v)<=3 and v[0]==0 and len(v)==len(d["rating_gaps"])
            assert d["chosen_rank"]==(v.index(min(v)) if min(v)<-.7 else 0)


def run(scratch,arms,cases=CASES,archive="games",all_arms=ARMS):
    jobs=[(t,s,a) for t,s in cases for a in arms]
    out=Path(scratch)/"games"
    out.mkdir(exist_ok=True,parents=True)
    def worker(job):
        t,s,a=job
        dest=out/f"{s}_{a}.json"
        model=ex.ROOT/"models/spatial_bc4.txt" if a=="base" else DATA/(a+".json")
        if not dest.exists():
            g=ex.call("game",["--rank-play",t,s,"screen","base" if a=="base" else model.relative_to(ex.ROOT)])
            audit(g,a)
            g.update(arm=a,sha=checksum(model))
            ex.save(dest,g)
        assert json.loads(dest.read_text())["sha"]==checksum(model)
    pilot=4*len(arms)
    ex.execute(jobs[:pilot],worker,4)
    cpu=sum(json.loads((out/f"{s}_{a}.json").read_text())["cpu_ticks"] for t,s,a in jobs[:pilot])/100
    print("pilot CPU",cpu,flush=True)
    assert cpu<=32*len(arms)
    ex.execute(jobs[pilot:],worker,4)
    if arms!=("base",):
        with gzip.open(DATA/(archive+".jsonl.gz"),"wt") as f:
            for t,s in cases:
                for a in all_arms:
                    print(json.dumps(json.loads((out/f"{s}_{a}.json").read_text()),separators=(",",":")),file=f)


if __name__=="__main__":
    run(sys.argv[1],ARMS[:1] if sys.argv[2]=="base" else ARMS[1:])
