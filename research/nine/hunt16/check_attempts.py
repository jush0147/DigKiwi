"""Keep interrupted source 14 in the denominator without inventing a score."""
import gzip,json,sys
from statistics import mean
from pathlib import Path

folder = Path(__file__).resolve().parent
sys.path.insert(0,str(folder.parent/"full"))
from score import inspect,key
assert sys.argv[-1]=="hunt16"
attempts = []
for i in range(16):
    for a in "AD":
        p = folder/"raw"/f"{i:02}-{a}.gz"
        if not p.exists():
            assert (i,a)==(14,"D")
            attempts.append(dict(index=i,seed=key(i),arm=a,status="interrupted"))
            continue
        with gzip.open(p) as f:
            events = list(map(json.loads,f))
        assert events[0]["args"]==[key(i),"100","0","zero",a]
        inspect(events,a)
        e=events[-1]
        attempts.append(dict(index=i,seed=key(i),arm=a,host="local" if i==14 else "actions",
            status=e["status"],locks=e["pieces"],cleared=e["cleared"],cpu_s=e["cpu_us"]/1e6))
for a in "AD":
    scores = [r["locks"] for r in attempts if r["arm"]==a and r["status"]=="finish"]
    print(a,len(scores),min(scores),mean(scores))
(folder/"attempts.json").write_text(json.dumps(attempts,indent=2)+"\n")
