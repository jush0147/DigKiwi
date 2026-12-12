"""CPU-only, paired whole-deal research. No suffix enters action selection."""
import sys, json, gzip
from pathlib import Path
HERE=Path(__file__).resolve().parent
DATA=HERE/"data"
sys.path.insert(0,str(HERE.parent/"finite9_imitation"))
from games import ex, checksum
from run import audit_game,trajectory_queue
from report import stats

ARMS={"base":(80,4),"two":(80,2),"known80":(80,0),"strata160":(160,0)}
DEV=[(t,s+i) for i in range(8) for t,s in (("fresh9",12105217001),("cap9",12134856001))]
TEST=[(t,s+i) for i in range(20) for t,s in (("fresh9",12203148001),("cap9",12234761001))]
ex.PLAN.update(order_seed=755808,budget={"game":{"cpu":25,"wall":90}})


def audit(g):
    audit_game(g)
    width,w=ARMS[g["variant"]]
    assert g["profile"]=="screen" and g["reveal"]=="atomic"
    for t in g["turns"]:
        assert not t["added"] and not t.get("rerank")
        b=t["performance"]["searches"][0]["branches"]
        assert b["beam_width"]==width and not b["wide_endgame"] and not b["dedicated_endgame"]
        assert b["root_pimc_worlds"] in (0,w)
        assert b["planned_remaining"]==b["branch_remaining"]==b["actual_remaining"]==t["before"]["garbage"]


def collect(tag,scratch):
    assert tag in ("dev","repeat","test")
    assert checksum(ex.ROOT/"models/spatial_bc4.txt")==ex.PLAN["bc4_sha256"]
    assert not {s for _,s in TEST}&{s for _,s in DEV}
    jobs=[(t,s,a,511037219+i if tag=="repeat" else "actual")
          for i,(t,s) in enumerate(TEST if tag=="test" else DEV) for a in ARMS]
    file=DATA/(tag+".jsonl.gz")
    if scratch!="audit":
        out=Path(scratch)/tag
        out.mkdir(parents=True,exist_ok=True)
        def worker(job):
            t,s,a,w=job
            path=out/f"{s}_{a}.json"
            if not path.exists():
                g=ex.call("game",["--9l-diversity",t,s,a,w])
                audit(g)
                g["suffix"]=w
                ex.save(path,g)
        ex.execute(jobs[:16],worker,4)
        cpu=sum(json.loads((out/f"{s}_{a}.json").read_text())["cpu_ticks"] for t,s,a,w in jobs[:16])/100
        print(tag,"pilot",cpu,flush=True)
        assert cpu<=100
        ex.execute(jobs[16:],worker,4)
        with gzip.open(file,"wt") as f:
            for t,s,a,w in jobs:
                print(json.dumps(json.loads((out/f"{s}_{a}.json").read_text()),separators=(",",":")),file=f)
    rows=ex.load(file)
    for g,job in zip(rows,jobs,strict=True):
        assert (g["task"],g["seed"],g["variant"],g["suffix"])==job
        audit(g)
        if g["variant"]=="base":
            base=g
            stream={}
        assert g["turns"][0]["before"]==base["turns"][0]["before"]
        assert [u["inputs"] for u in g["roll_in"]]==[u["inputs"] for u in base["roll_in"]]
        for i,c in trajectory_queue(g["turns"]).items():
            assert stream.setdefault(i,c)==c
    print(tag,"CPU",sum(g["cpu_ticks"] for g in rows)/100,flush=True)
    return rows


if __name__=="__main__":
    collect(*sys.argv[1:])
