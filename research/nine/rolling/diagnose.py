"""Describe play before any discrepancy between intended and real landing."""
from compare import games, folder, arms, gzip, json, mean, save

rows = []
for (i,a),r in sorted(games.items()):
    panel = "hunt16" if a in ("A","D") else "rolling"
    with gzip.open(folder.parent/panel/"raw"/f"{i:02}-{a}.gz") as f:
        meta,*ts,end = map(json.loads,f)
    # Measure before the recorded action. Turn numbers below start at 1.
    def height(t):
        return max(j+1 for j,x in enumerate(t["rows"]) if x)
    def cells(t):
        return sum(x.bit_count() for x in t["rows"][t["g"]:])
    mismatch = [t for t in ts if not t.get("landing_ok",True)]
    high = [t for t in ts if height(t)>=16]
    def first(group):
        return group[0]["turn"]+1 if group else None
    clean = ts[:first(mismatch)-1] if mismatch else ts
    rows.append(dict(index=i,arm=a,status=end["status"],cleared=end["cleared"],pieces=end["pieces"],
        bad=len(mismatch),first_bad=first(mismatch),first_high=first(high),max_height=max(map(height,ts)),
        max_cells=max(map(cells,ts)),max_cells_before_bad=max(map(cells,clean),default=None),
        height_at_bad=height(mismatch[0]) if mismatch else None,
        first40_cells=mean(map(cells,ts[:40])),first40_digs=100-ts[40]["remaining"] if len(ts)>40 else None))
save(folder,"landings.csv",rows)
for a in arms:
    group = [r for r in rows if r["arm"]==a]
    print(a,"first40_cells",mean(r["first40_cells"] for r in group),
        "first40_digs",[r["first40_digs"] for r in group],
        "first high/bad",[(r["first_high"],r["first_bad"]) for r in group])
