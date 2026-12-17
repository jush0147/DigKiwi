"""Identify exact returns to the same public state, without comparing estimates."""
import json
import gzip
from pathlib import Path

here=Path(__file__).resolve().parent
keys=("turn","rows","deadline","cur","hold","q","draws","mask","spawned","remaining","g")


def load(i,arm):
    with gzip.open(here/"games"/f"{i:02}-{arm}.gz") as f:
        h,*steps,end=map(json.loads,f)
    assert end["status"]=="finish"
    return steps


out=[]
for r in json.loads((here/"results.json").read_text()):
    i=r["i"]
    for k,(a,b) in enumerate([("original","once"),("once","repeat")]):
        c=r["repeat"]["changes"]
        if len(c)<=k:
            continue
        t=c[k]["turn"]
        x,y=load(i,a),load(i,b)
        same=[j for j in range(t,min(len(x),len(y))) if all(x[j][key]==y[j][key] for key in keys)]
        # After the last override both policies follow the same continuation.
        after=t if k==0 else c[-1]["turn"]
        rejoin=next((j for j in same if j>=after),None)
        if rejoin is not None:
            assert x[rejoin:]==y[rejoin:]
        out.append(dict(i=i,comparison=b,turn=t,delta=len(y)-len(x),first_equal_after=same[0] if same else None,
                        identical_suffix_after=rejoin))
(here/"rejoin.json").write_text(json.dumps(out,indent=2)+"\n")
for entry in out:
    if entry["delta"]==0:
        print(entry)
