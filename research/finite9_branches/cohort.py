"""Equal-budget full 9L evaluation, paired across legal deals."""
from pathlib import Path
import sys,json,gzip
HERE=Path(__file__).resolve().parent
DATA=HERE/"data"
sys.path.insert(0,str(HERE.parent/"finite9_diversity"))
from collect9 import ex,checksum,audit_game,trajectory_queue
sys.path.insert(0,str(HERE.parent/"finite9_diversity"))
from analyze import paired,summarize,cost,route

ARMS=("base","progress","reserve")
CASES=[(t,s+i) for i in range(24) for t,s in (("fresh9",12517248001),("cap9",12551937001))]
ex.PLAN.update(order_seed=125479,budget={"game":{"cpu":25,"wall":90}})


def check(g):
    audit_game(g)
    arm=g["variant"]
    assert g["profile"]=="screen" and g["reveal"]=="atomic" and arm in ARMS+("world_reserve","combined")
    for t in g["turns"]:
        b=t["performance"]["searches"][0]["branches"]
        assert b["stratify_rem_g"]==(arm in ("progress","reserve","combined"))
        assert b["stratify_reserve"]==(arm in ("reserve","combined"))
        assert b["root_pimc_worlds"] in (0,4) and b["beam_width"]==80
        assert not b["wide_endgame"] and not b["dedicated_endgame"]
        assert not t["added"] and not t.get("rerank")
        assert b["planned_remaining"]==b["branch_remaining"]==b["actual_remaining"]==t["before"]["garbage"]


def run(scratch,tag="trial",cases=CASES,arms=ARMS):
    assert checksum(ex.ROOT/"models/spatial_bc4.txt")==ex.PLAN["bc4_sha256"]
    path=DATA/(tag+".jsonl.gz")
    jobs=[(t,s,a) for t,s in cases for a in arms]
    if scratch!="audit":
        out=Path(scratch)/tag
        out.mkdir(parents=True,exist_ok=True)
        def worker(job):
            t,s,a=job
            file=out/f"{s}_{a}.json"
            if not file.exists():
                g=ex.call("game",["--9l-diversity",t,s,a,"actual"])
                check(g)
                ex.save(file,g)
        n=4*len(arms)
        ex.execute(jobs[:n],worker,4)
        cpu=sum(json.loads((out/f"{s}_{a}.json").read_text())["cpu_ticks"] for t,s,a in jobs[:n])/100
        print("pilot",cpu,flush=True)
        assert cpu<=32*len(arms)
        ex.execute(jobs[n:],worker,4)
        with gzip.open(path,"wt") as f:
            for t,s,a in jobs:
                print(json.dumps(json.loads((out/f"{s}_{a}.json").read_text()),separators=(",",":")),file=f)
    rows=ex.load(path)
    groups={k:[] for k in arms}
    for g,job in zip(rows,jobs,strict=True):
        assert (g["task"],g["seed"],g["variant"])==job
        check(g)
        if g["variant"]=="base":
            ref=g
            stream={}
        assert route_prefix(g)==route_prefix(ref)
        assert g["turns"][0]["before"]==ref["turns"][0]["before"]
        for i,c in trajectory_queue(g["turns"]).items():
            assert stream.setdefault(i,c)==c
        groups[g["variant"]].append(g)
    return groups


def route_prefix(g):
    return [t["inputs"] for t in g["roll_in"]]


if __name__=="__main__":
    run(sys.argv[1])
