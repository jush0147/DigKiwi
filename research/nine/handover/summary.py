"""Check the first observable departure from the uncapped search on each source."""
import csv
import gzip
import json
from pathlib import Path

folder = Path(__file__).resolve().parent
with (folder/"games.csv").open() as f:
    games = {(int(r["index"]),r["arm"]): r for r in csv.DictReader(f)}


def turns(i,arm):
    with gzip.open(folder/"raw"/f"{i:02}-{arm}.gz") as f:
        return list(map(json.loads,f))[1:-1]


rows = []
for i in range(8):
    a,b = turns(i,"R6"),turns(i,"U")
    u = games[i,"U"]
    changed = None
    first = None
    count = 0
    for j,(x,y) in enumerate(zip(a,b),1):
        assert all(x[k]==y[k] for k in ("cur","hold","mask","q","remaining","rows","spawned","g"))
        c = y.get("contest",{})
        if c.get("before") and c["before"]>len(c["scored"]):
            first = first or j
            count += 1
        if x["path"]!=y["path"]:
            changed = j
            assert first and c["before"]>len(c["scored"])
            break
    if changed is None:
        assert len(a)==len(b)
    row = {arm:int(games[i,arm]["pieces"]) for arm in ("R","R6","U")}
    row.update({k:int(u[k]) for k in ("suggested","retained","accepted","challenged","reduced","saved_roots")})
    row.update(first_cut=first,first_change=changed,common_cuts=count,
               saved_cpu=round(float(games[i,"R6"]["cpu_s"])-float(u["cpu_s"]),3))
    rows.append(dict(index=i,**row))
    print(i,*row.values())
with (folder/"paired.csv").open("w") as f:
    writer = csv.DictWriter(f,fieldnames=rows[0],lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
print({k:sum(r[k] for r in rows) for k in ("suggested","retained","accepted","challenged","reduced","saved_roots","common_cuts")})
