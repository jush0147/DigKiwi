"""Prospective cap9-only cohort. No score enters resampling eligibility."""
from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent
DATA = HERE/"data"
sys.path.insert(0, str(HERE.parent/"finite9_frozen19"))
from frozen import (CASES, LAST, VALID, PREVIOUS, WEIGHTS, DIGEST, checksum,
                    audit_joint, check_pair, ex, pairs, run)
from forks import trajectory_queue

SEEDS = list(range(13462831001,13462831121))


def collect(out):
    assert checksum(WEIGHTS)==DIGEST
    w = json.loads(WEIGHTS.read_text())
    train = json.loads((PREVIOUS/"expanded_fit.json").read_text())["events"]
    known = {r["seed"] for r in train}|{s for _,s in CASES+LAST+VALID}
    assert len(set(SEEDS)-known)==120
    jobs = [("cap9",s,a,0,0) for s in SEEDS for a in ("base","expanded")]
    live = run("stack",jobs,out,data_dir=DATA)
    events = {}
    for i,(x,y) in enumerate(pairs(live)):
        record = audit_joint(x,y,w)
        if record:
            events[i] = record
    chosen = [(i,j) for i,(j,d) in events.items() if d["take"]][:8]
    print("eligible",len(events),"forks",len(chosen),flush=True)
    jobs = [("cap9",SEEDS[i],a,1056112001+10*i+k,j)
            for i,j in chosen for k in range(2) for a in ("base","once_plain160")]
    replay = run("replay",jobs,out,data_dir=DATA)
    for n,(x,y) in enumerate(pairs(replay)):
        i,j = chosen[n//2]
        assert check_pair(x,y)==j
        for g,ref in zip((x,y),live[2*i:2*i+2],strict=True):
            for u,v in zip(g["turns"][:j],ref["turns"][:j],strict=True):
                assert u["inputs"]==v["inputs"] and u["before"]==v["before"]
    return live,events,chosen,replay


if __name__=="__main__":
    collect(sys.argv[1])
