"""Compare all five policies on the eight shared sources after full/score.py."""
import csv
import gzip
import json
import sys
from pathlib import Path
from statistics import mean

folder = Path(__file__).resolve().parent
sys.path.insert(0,str(folder.parents[1]/"actual_moves"))
from audit import history
sys.path.insert(0,str(folder.parents[1]/"zero_local"))
from analyze import interval, save

def read(panel):
    return list(csv.DictReader((folder.parent/panel/"games.csv").open()))

arms = ["A","D","L4","L6","R"]
rows = [r for panel in ("hunt16","rolling") for r in read(panel) if int(r["index"])<8]
games = {(int(r["index"]),r["arm"]):r for r in rows}
assert len(rows)==len(games)==40
phases = []
for i in range(8):
    sequences,holes = [],[]
    assert len({games[i,a]["seed"] for a in arms})==1
    for a in arms:
        panel = "hunt16" if a in ("A","D") else "rolling"
        with gzip.open(folder.parent/panel/"raw"/f"{i:02}-{a}.gz") as f:
            meta,*ts,end = map(json.loads,f)
        assert meta["args"][0]==games[i,a]["seed"]
        sequences.append(list(history(ts))[-1])
        seen = {}
        for t in ts:
            if a in ("L4","L6"):
                assert isinstance(t["landing_ok"],bool)
            for k,x in enumerate(reversed(t["rows"][:t["g"]]),100-t["remaining"]):
                assert seen.setdefault(k,x)==x
        holes.append(list(seen.values()))
        if end["status"]!="finish":
            continue
        digs = [0]+[j for j in range(1,len(ts)) if ts[j]["remaining"]<ts[j-1]["remaining"]]+[len(ts)]
        assert len(digs)==101
        for start,stop in [(0,9),(9,91),(91,100),(0,100)]:
            gaps = [digs[j+1]-digs[j]-1 for j in range(start,stop)]
            turns = ts[digs[start]:digs[stop]]
            phases.append(dict(index=i,arm=a,start=start+1,stop=stop,locks=len(turns),
                direct=gaps.count(0),long_count=sum(g>=3 for g in gaps),
                long_prep=sum(g for g in gaps if g>=3),max_prep=max(gaps),
                mean_cells=mean(sum(x.bit_count() for x in t["rows"][t["g"]:]) for t in turns)))
    for group in (sequences,holes):
        ref = max(group,key=len)
        assert all(ref[:len(seq)]==seq for seq in group)
save(folder,"shared_phases.csv",phases)

summary = {}
for a in arms:
    g = [games[i,a] for i in range(8)]
    score = [int(r["cost"]) for r in g]
    d = {k:mean(float(r[k]) for r in g) for k in ("cpu_s","nodes","peak_mib","ds_worlds")}
    d.update(score=score,mean=mean(score),finish=sum(r["status"]=="finish" for r in g),
             counts={k:sum(x<=k for x in score) for k in (161,170,175,180,185)},
             cropped=sum(int(r.get("cropped",0)) for r in g),
             mismatch=sum(int(r.get("landing_mismatch",0)) for r in g))
    summary[a] = d
for a,b in (("L4","D"),("L6","D"),("L4","R"),("L6","R"),("R","D"),("D","A")):
    delta = [x-y for x,y in zip(summary[a]["score"],summary[b]["score"])]
    summary[a+"-"+b] = dict(delta=delta,difference=mean(delta),ci=interval(delta),
        wins=sum(x<0 for x in delta),ties=delta.count(0),losses=sum(x>0 for x in delta),
        cpu_ratio=summary[a]["cpu_s"]/summary[b]["cpu_s"])
(folder/"shared.json").write_text(json.dumps(summary,indent=2)+"\n")
for k,v in summary.items():
    print(k,v)
