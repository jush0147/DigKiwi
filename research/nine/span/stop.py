"""Directly run C3 with the irreversible 161-piece budget stop on index zero."""
import gzip,json,subprocess,sys
from pathlib import Path
folder=Path(__file__).resolve().parent
sys.path.insert(0,str(folder.parent/"full"))
from run import key,audit,binary,panel

assert panel=="span"
path=folder/"stop.jsonl.gz"
if "--generate" in sys.argv:
    cmd=["prlimit","--cpu=300:300","--",binary,key(0),"R6","skip-discarded","staged","span=3","lock-clock","hunt161"]
    data=subprocess.check_output(cmd)
    with path.open("xb") as f:
        f.write(gzip.compress(data,mtime=0))
with gzip.open(path) as f:
    events=list(map(json.loads,f))
steps=audit(events)
end=events[-1]
assert end["status"]=="over161" and sum(1-s["dig"] for s in steps)==62
with gzip.open(folder/"raw/00-C3.gz") as f:
    full=list(map(json.loads,f))
for t,r in zip(events[1:-1],full[1:len(events)-1],strict=True):
    assert all(t[k]==r[k] for k in ("path","nodes","rows","mask","cur","hold","q","remaining","g"))
    assert t.get("route")==r.get("route")
assert len(events)<len(full) and full[-1]["pieces"]>161
print(end)
