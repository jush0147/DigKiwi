"""Live paired policy evaluation. Only rejections need a third trajectory."""
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE/"data"
sys.path.insert(0, str(HERE.parent/"finite9_replication"))
from collect_replica import PREVIOUS, CASES as LAST, run, check_pair, ex, pairs
from landing import VALID, checksum

WEIGHTS = PREVIOUS/"expanded.json"
DIGEST = "bdad03d2b2bd87f58bdf65d370405de47316b2d7147444a42c7d6c6f0169dbe5"
CASES = [(t,s+i) for i in range(48) for t,s in
         (("fresh9",13318473001),("cap9",13364192001))]


def audit_joint(base, model, w):
    lock = check_pair(base, model)
    logs = [(j,t["placement"]) for j,t in enumerate(model["turns"],1) if "placement" in t]
    if not logs:
        assert not lock
        return None
    [(j,d)] = logs
    score = sum(a*b for a,b in zip(w,d["diff"],strict=True))
    assert math.isclose(score,d["prediction"],abs_tol=1e-10)
    assert (score<0)==d["take"] and lock==(j if d["take"] else 0)
    if lock:
        x,y = [g["turns"][j-1] for g in (base,model)]
        assert ("Hold" in x["inputs"])==("Hold" in y["inputs"])
    return j,d


def collect(out):
    assert checksum(WEIGHTS)==DIGEST
    w = json.loads(WEIGHTS.read_text())
    train = json.loads((PREVIOUS/"expanded_fit.json").read_text())["events"]
    known = {r["seed"] for r in train}|{s for _,s in LAST+VALID}
    assert len({s for _,s in CASES}-known)==96
    jobs = [(t,s,a,0,0) for t,s in CASES for a in ("base","expanded")]
    rows = run("live",jobs,out,data_dir=DATA)
    events = {}
    for i,(x,y) in enumerate(pairs(rows)):
        record = audit_joint(x,y,w)
        if record:
            events[i] = record
    rejected = [i for i,(j,d) in events.items() if not d["take"]]
    print("eligible",len(events),"rejected",len(rejected),flush=True)
    if len(rejected)>48:
        return rows,events,None
    jobs = [(*CASES[i],"always",0,0) for i in rejected]
    control = run("control",jobs,out,data_dir=DATA)
    always = rows[1::2]
    for i,g in zip(rejected,control,strict=True):
        j,d = events[i]
        assert check_pair(rows[2*i],g)==j
        q = g["turns"][j-1]["placement"]
        assert q["diff"]==d["diff"] and q["take"] and q["prediction"] is None
        always[i] = g
    return rows,events,always


if __name__=="__main__":
    collect(sys.argv[1])
