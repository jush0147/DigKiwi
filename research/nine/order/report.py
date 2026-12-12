"""Paired complete games, independent of tail diagnostics."""
import json
from statistics import mean,median,stdev
from collections import Counter
from pathlib import Path

here=Path(__file__).resolve().parent
rows=json.loads((here/"results.json").read_text())
seeds={r["seed"] for r in rows}
assert len(rows)==len(seeds)==24
for src in ["joins","once","setloss","setloss/confirm"]:
    assert seeds.isdisjoint(r["seed"] for r in json.loads((here.parent/src/"results.json").read_text()))
out={}
for arm in ["original","sorted","ordered"]:
    data=[r[arm] for r in rows]
    scores=[a["score"] for a in data]
    cpu=sum(a["cpu_s"] for a in data)
    out[arm]=dict(mean=mean(scores),median=median(scores),scores=dict(sorted(Counter(scores).items())),
        le13=sum(v<=13 for v in scores),ge17=sum(v>=17 for v in scores),
        finished=sum(a["status"]=="finish" for a in data),nodes=sum(a["nodes"] for a in data),
        cpu_s=cpu,cpu_per_game=cpu/24,cpu_per_lock=cpu/sum(a["pieces"] for a in data))
for key in rows[0]["first_change"]:
    a,b=key.split("-")
    d=[r[a]["score"]-r[b]["score"] for r in rows]
    margin=2.06865761*stdev(d)/24**.5
    out[key]=dict(d=d,mean=mean(d),ci95=[mean(d)-margin,mean(d)+margin],
        wins=sum(v<0 for v in d),ties=d.count(0),losses=sum(v>0 for v in d),
        changed=sum(r["first_change"][key] is not None for r in rows))
print(out)
(here/"summary.json").write_text(json.dumps(out,indent=2)+"\n")
