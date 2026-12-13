"""Reproduce pilot design comparisons on previously used data only."""
from check import folder,read,survivors,save
import json

data=[t['draw'] for path in sorted((folder.parent/"reuse/raw").glob("*-base.gz"))
      for t in read(path)[1:-1]]
assert len(data)==216
focus=[json.loads(p.read_text())["draw"] for p in sorted((folder.parent/"handover").glob("focus-*.json"))]
rows=[]
for n in (4,8):
    for gap in (50,100,150):
        for label,group in (("reuse",data),("focus",focus)):
            missed=work=saved=0
            for t in group:
                scores=dict(t["scores"])
                if scores:
                    keep=survivors(scores,n,gap)
                    missed+=int(t["chosen"] not in keep)
                    work+=len(scores)*16
                    saved+=(16-n)*(len(scores)-len(keep))
            rows.append(dict(worlds=n,gap=gap,source=label,missed=missed,work=work,saved=saved))
save("development.csv",rows)

# Post-hoc cost only. Does not simulate subsequent decisions.
fixed=[t['draw'] for p in sorted((folder/"probes").glob("*-full.gz")) for t in read(p)[1:-1]]
for label,group in (("reuse",data),("fixed",fixed)):
    extra=sum(bool(t["scores"]) and t["scores"][0][0] not in survivors(dict(t["scores"])) for t in group)
    print(label,"additional worlds to retain first candidate",12*extra)
