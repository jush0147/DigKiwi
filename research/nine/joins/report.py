from collections import Counter
from math import sqrt
from statistics import mean,median,stdev
from pathlib import Path
import json

here=Path(__file__).resolve().parent
rows=json.loads((here/"results.json").read_text())
assert len({r["seed"] for r in rows})==len(rows)==24
out={}
for arm in ("original","joined"):
    s=[r[arm] for r in rows]
    scores=[a["score"] for a in s]
    cpu=sum(a["cpu_s"] for a in s)
    out[arm]=dict(mean=mean(scores),median=median(scores),scores=dict(sorted(Counter(scores).items())),
        le13=sum(n<=13 for n in scores),ge17=sum(n>=17 for n in scores),
        finished=sum(a["status"]=="finish" for a in s),nodes=sum(a["nodes"] for a in s),
        cpu_s=cpu,cpu_per_game=cpu/24,cpu_per_lock=cpu/sum(a["pieces"] for a in s))
d=[r["joined"]["score"]-r["original"]["score"] for r in rows]
m=2.0686576104190406*stdev(d)/sqrt(24)
out["delta"]=dict(d=d,mean=mean(d),ci95=[mean(d)-m,mean(d)+m],wins=sum(v<0 for v in d),
                  ties=d.count(0),losses=sum(v>0 for v in d),
                  changed=sum(r["first_change"] is not None for r in rows))
print(out)
(here/"summary.json").write_text(json.dumps(out,indent=2)+"\n")
