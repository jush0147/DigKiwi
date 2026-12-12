"""Check source separation, actual game stream, replay, scores and paired uncertainty."""
import gzip
import hashlib
import json
import random
from collections import Counter
from statistics import mean,median
import subprocess
import sys

from validate import out,binary,seed
sys.path.insert(0,str(out.parent/"actual_moves"))
from audit import history, seed as old_seed

trained_hash = hashlib.sha256((out/"route-v1.txt").read_bytes()).hexdigest()
test_sources = {seed(i) for i in range(64)}
assert len(test_sources)==64
for split,n in (("train",300),("dev",12),("final",200)):
    assert test_sources.isdisjoint(str(old_seed(split,i)) for i in range(n))
bank = list((out.parent/"route_bank"/"raw").glob("*.gz"))
assert len(bank)==800
for p in bank:
    assert json.load(gzip.open(p))["seed"] not in test_sources
for panel in ("real_preview/fresh","paired_training/dev","paired_training/final"):
    for p in (out.parent/panel).glob("*.gz"):
        with gzip.open(p) as f:
            assert json.loads(next(f))["args"][0] not in test_sources

def load(i,arm):
    raw = gzip.decompress((out/"test"/f"{i:03}-{arm}.gz").read_bytes())
    header,*turns,end = map(json.loads,raw.splitlines())
    assert header["args"][:5]==[seed(i),"9","0","formal",arm]
    if arm=="trained":
        assert header["sha256"]==trained_hash
    verify = "--replay" if end["status"]=="finish" else "--replay-cap"
    subprocess.run([binary,verify],input=raw,check=True)
    stream = list(history(turns))[-1]
    return dict(cost=end["pieces"] if end["status"]=="finish" else 49,
                cpu=header["cpu_s"],nodes=sum(t["nodes"] for t in turns),
                stream=stream,opening=turns[0]["rows"],paths=[t["path"] for t in turns])

pairs = [(load(i,"base"),load(i,"trained")) for i in range(64)]
for a,b in pairs:
    assert a["opening"]==b["opening"]
    assert a["stream"].startswith(b["stream"]) or b["stream"].startswith(a["stream"])
delta = [b["cost"]-a["cost"] for a,b in pairs]
rng = random.Random(55128)
boot = sorted(mean(rng.choices(delta,k=len(pairs))) for _ in range(10000))
same = sum(a["paths"]==b["paths"] for a,b in pairs)
report = dict(identical_paths=same,hash=trained_hash,delta=delta,mean_delta=mean(delta),
              wins=sum(d<0 for d in delta),ties=delta.count(0),losses=sum(d>0 for d in delta),
              interval=[boot[249],boot[9749]])
for j,arm in enumerate(("base","trained")):
    runs = [p[j] for p in pairs]
    scores = [r["cost"] for r in runs]
    report[arm] = dict(total=sum(scores),mean=mean(scores),median=median(scores),
                       failures=scores.count(49),distribution=dict(sorted(Counter(scores).items())),
                       cpu_s=sum(r["cpu"] for r in runs),nodes=sum(r["nodes"] for r in runs))
(out/"evaluation.json").write_text(json.dumps(report,indent=2)+"\n")
print({k:v for k,v in report.items() if k!="delta"})
