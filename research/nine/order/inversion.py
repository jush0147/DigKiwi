"""Check all simulator first locks under both orders for the two reversals."""
import gzip
import json
import subprocess
from proof import solve, game, here, cases

rows=list(map(json.loads,gzip.open(here/"proof.jsonl.gz")))
selected={(r["i"],r["turn"]-1):r for r in rows if r.get("recoverable") and not r["reverse"]["route"]}
assert len(selected)==2
out=[]
for i,t,j,a,b,remaining in cases():
    if (i,t) not in selected:
        continue
    row=selected[i,t]
    print(i,a["obs"]["cur"],a["obs"]["hold"],a["obs"]["q"],b["obs"]["q"],remaining+1)
    moves=json.loads(subprocess.check_output([game,"--opening-locks"],input=json.dumps(a["obs"]).encode()))
    trials=[]
    for m in moves:
        r=[solve(dict(s["obs"],force_first=m["path"],budget=remaining+1)) for s in (a,b)]
        trials.append(dict(move=m,original=r[0],swapped=r[1]))
    assert not any("UNKNOWN" in str(x) for x in trials)
    good=[{k for k,x in enumerate(trials) if x[z]["route"]} for z in ("original","swapped")]
    print(len(moves),good,good[0]&good[1])
    out.append(dict(i=i,turn=t+1,limit=remaining+1,original=a["obs"],swapped=b["obs"],trials=trials))
(here/"inversion.json.gz").write_bytes(gzip.compress(json.dumps(out).encode(),mtime=0))
