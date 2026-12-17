"""Before the earliest top-out, everyone has dug 18 rows with matching landings."""
import csv,gzip,json
from statistics import mean
from pathlib import Path

folder = Path(__file__).resolve().parent
rows = []
for i in range(8):
    for a in ("A","D","L4","L6","R"):
        p = folder if a in ("L4","L6","R") else folder.parent/"hunt16"
        m,*ts,e = map(json.loads,gzip.open(p/"raw"/f"{i:02}-{a}.gz"))
        for n in (4,6,9,12,18):
            k = next(k for k,t in enumerate(ts) if t["remaining"]==100-n)
            assert all(t.get("landing_ok",True) for t in ts[:k])
            t = ts[k]
            cells = sum(x.bit_count() for x in t["rows"][t["g"]:])
            rows.append(dict(index=i,arm=a,digs=n,locks=k,cells=cells,visible=t["g"]))
with (folder/"early.csv").open("w") as f:
    w=csv.DictWriter(f,rows[0].keys(),lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
for a in ("A","D","L4","L6","R"):
    print(a,[(n,*(mean(r[key] for r in rows if r["arm"]==a and r["digs"]==n)
          for key in ("locks","cells"))) for n in (4,6,9,12,18)])
