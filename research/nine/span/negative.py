"""A legal input replay must fail if its stored commitment or budget certificate is forged."""
import gzip,json,subprocess,sys
from pathlib import Path

folder=Path(__file__).resolve().parent
with gzip.open(folder/"stop.jsonl.gz") as f:
    events=list(map(json.loads,f))
def run(game):
    return subprocess.run([Path(sys.argv[1]).resolve()/"zero_local","audit"],
        input=json.dumps(dict(game=game)).encode(),stdout=subprocess.PIPE,stderr=subprocess.PIPE)
ok=run(events)
assert ok.returncode==0,ok.stderr
ts=events[1:-1]
r=next(t["route"] for t in ts if t.get("route",{}).get("used"))
old=r["prior"]
r["prior"]=old+1 if (old-1)%10<9 else old-1
bad=run(events)
assert bad.returncode!=0 and b"route mismatch" in bad.stderr
r["prior"]=old
early=events[:-2]+[dict(events[-1],pieces=len(ts)-1,cleared=100-ts[-1]["remaining"])]
assert early[-1]["pieces"]+100-early[-1]["cleared"]==161
assert run(early).returncode!=0
print("Original accepted. Shifted landing and premature stop rejected.")
