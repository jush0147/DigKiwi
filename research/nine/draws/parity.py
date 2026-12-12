"""Verify actual 64-world engine against four separately saved batches."""
import gzip
import json
import subprocess
import sys
from probe import binary,folder,replay
from score import rank,best

raw = replay(0)
seed = json.loads(raw.splitlines()[0])["args"][0]
data = (open(sys.argv[2],"rb").read() if len(sys.argv)>2 else
        subprocess.check_output([binary,seed,"S","probe","batch=0"],input=raw))
runs = [list(map(json.loads,gzip.open(folder/"raw"/f"00-{b:02}.gz")))[1:-1] for b in range(4)]
rows = list(map(json.loads,data.splitlines()))[1:-1]
assert len(rows)==12
for j,t in enumerate(rows):
    d = t["draw"]
    assert t["world_count"]==64
    parts = [r[j]["draw"] for r in runs]
    for k in ("queues","holes"):
        assert d[k]==[seq for p in parts for seq in p[k]]
    scores = dict(d["scores"])
    assert all(list(scores)==list(dict(p["scores"])) for p in parts)
    for root,v in scores.items():
        assert v==[x for p in parts for x in dict(p["scores"])[root]]
    assert d["chosen"]==best({k:rank(v) for k,v in scores.items()})
print("Passed",len(rows),"states")
