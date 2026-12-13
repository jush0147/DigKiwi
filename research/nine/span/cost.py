"""Estimate attempts per process CPU hour from cumulative timestamps. No future used for stopping."""
import gzip,json,sys
from pathlib import Path
from statistics import mean
folder=Path(__file__).resolve().parent
sys.path.insert(0,str(folder.parents[1]/"zero_local"))
from analyze import interval,save

def game(i,arm):
    with gzip.open(folder/"raw"/f"{i:02}-{arm}.gz") as f:
        meta,*ts,end=map(json.loads,f)
    assert end["status"]=="finish"
    clocks=[t["start_us"] for t in ts]+[end["cpu_us"]]
    assert clocks==sorted(clocks)
    lower=[j+t["remaining"] for j,t in enumerate(ts)]+[end["pieces"]]
    assert lower[0]==100 and all(b-a in (0,1) for a,b in zip(lower,lower[1:]))
    stop=next((j for j,v in enumerate(lower) if v>161),len(ts))
    assert stop==len(ts) or lower[stop]==162
    data=dict(index=i,arm=arm,pieces=len(ts),full=end["cpu_us"]/1e6,
              hunt=clocks[stop]/1e6,locks=stop,cleared=100+stop-lower[stop],
              follows=sum(t.get("route",{}).get("used",False) for t in ts[:stop]))
    return ts,data

def compare(base,other):
    skipped=0
    for j,(x,y) in enumerate(zip(base,other),1):
        assert all(x[k]==y[k] for k in ("rows","cur","q","hold","mask","g","remaining","spawned"))
        used=y.get("route",{}).get("used",False)
        skipped+=int(used)
        if x["path"]!=y["path"]:
            assert used
            return dict(first=j,shared=j,skipped=skipped)
    assert len(base)==len(other)
    return dict(first=None,shared=len(base),skipped=skipped)

arms=("R","P","C2","C3")
rows=[]
diff=[]
for i in range(8):
    games={}
    for a in arms:
        games[a],r=game(i,a)
        rows.append(r)
    for a in ("C2","C3"):
        diff.append(dict(index=i,arm=a,**compare(games["P"],games[a]),
                         delta=len(games[a])-len(games["P"])))
save(folder,"budget.csv",rows)
save(folder,"paired.csv",diff)
for a in arms:
    ts=[r for r in rows if r["arm"]==a]
    print(a, {k:mean(r[k] for r in ts) for k in ("full","hunt","locks","cleared","follows")})
summary={}
for mode in ("full","hunt"):
    costs={a:[r[mode] for r in rows if r["arm"]==a] for a in arms}
    summary[mode]={}
    for a in arms:
        cost=mean(costs[a])
        delta=[x-y for x,y in zip(costs[a],costs["P"])]
        summary[mode][a]=dict(cpu_s=cost,attempts_h=3600/cost,
            break_even_vs_P=cost/mean(costs["P"]),break_even_vs_R=cost/mean(costs["R"]),
            faster_than_P=sum(d<0 for d in delta),delta_P_ci=interval(delta))
        print(mode,a,summary[mode][a])
(folder/"rates.json").write_text(json.dumps(summary,indent=2)+"\n")
