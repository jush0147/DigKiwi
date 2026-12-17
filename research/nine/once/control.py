"""Known regression example. No forced moves in the new automatic run."""
import gzip
import json
from trial import here, play

old=here.parent/"conditional/repeat"
with gzip.open(old/"11-prefix2.gz") as f:
    h,*steps,end=map(json.loads,f)
(here/"games").mkdir(exist_ok=True)
row,t=play(-1,h["args"][0],"once")
assert row["score"]==16 and [c["turn"] for c in row["changes"]]==[2]
assert all(a["path"]==b["path"] for a,b in zip(t,steps,strict=True))
assert t[2:]==steps[2:]
print(row)
