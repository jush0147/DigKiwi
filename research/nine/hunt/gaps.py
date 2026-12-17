"""Describe runs of non-digging placements between digs. No controller feedback."""
import csv, gzip, json
from pathlib import Path
from statistics import mean

folder = Path(__file__).resolve().parent
rows = []
for panel in ("full","refill","hunt"):
    for i in range(2 if panel=="hunt" else 12):
        for arm in "AD":
            path = folder.parent/panel/"raw"/f"{i:02}-{arm}.gz"
            if not path.exists():
                assert panel=="hunt"
                continue
            header,*ts,end = map(json.loads,gzip.open(path))
            assert end["status"]=="finish" and end["cleared"]==100
            digs = [0]+[k for k in range(1,len(ts)) if ts[k]["remaining"]<ts[k-1]["remaining"]]+[len(ts)]
            assert len(digs)==101
            for start,stop in [(0,100),(0,9),(9,91),(91,100)]:
                gaps = [digs[j+1]-digs[j]-1 for j in range(start,stop)]
                count = sum(gaps)+stop-start
                assert count==digs[stop]-digs[start]
                rows.append(dict(panel=panel,i=i,arm=arm,first=start+1,last=stop,pieces=count,
                    direct=gaps.count(0),one=gaps.count(1),two=gaps.count(2),
                    three_plus=sum(x>=3 for x in gaps),spent_three_plus=sum(x for x in gaps if x>=3),
                    maximum=max(gaps)))
with (folder/"gaps.csv").open("w") as f:
    writer = csv.DictWriter(f,rows[0].keys(),lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
for a in "AD":
    for pb in (True,False):
        group = [r for r in rows if r["first"]==10 and r["arm"]==a and r["panel"]!="hunt"
                 and ((r["panel"]=="refill" and r["i"]==9)==pb)]
        print(a,pb,{k:round(mean(r[k] for r in group),2) for k in list(rows[0])[5:]})
