"""One prospective comparison. Entrance and end-state diagnostics are descriptive."""
from collections import Counter
from statistics import mean
import json
import sys

from stack_test import collect, DATA, PREVIOUS, ex, pairs, trajectory_queue
from analyze_replica import timing


def entrance(obs):
    rows = obs["board_bottom_up"]
    assert obs["garbage"] == 9 and len(rows) > 9
    assert not obs["deadline"].strip()
    assert all(row.count("G")==9 and row.count(".")==1 for row in rows[:9])
    stack = rows[9:]
    cells = sum(c!="." for row in stack for c in row)
    assert cells and not any("G" in row for row in stack)
    holes = [row.index(".") for row in rows[:9]]
    phase = obs["revealed"] % 7
    assert obs["bag_mask"].bit_count() == 7-phase
    return dict(hold=obs["hold"] or "empty", phase=phase, height=len(stack), cells=cells,
                holes=holes, top_covered=any(row[holes[-1]]!="." for row in stack))


def work(g, cells):
    if g["finish"] != "finished":
        return None
    skims = sum(t["lines"]-t["dug"] for t in g["turns"])
    exit_cells = g["turns"][-1]["ordinary_cells_after"]
    assert 4*len(g["turns"])+cells == 9+10*skims+exit_cells
    return dict(skims=skims, exit=exit_cells)


def group(rows):
    ds = [r["delta"] for r in rows]
    return dict(n=len(rows), offered=sum("lock" in r for r in rows),
                accepted=sum(r["take"] for r in rows), total=sum(ds),
                wins=sum(d<0 for d in ds), losses=sum(d>0 for d in ds))


def by_field(rows, field):
    return {k:group([r for r in rows if r[field]==k]) for k in sorted({r[field] for r in rows})}


def endpoints(base, model, events):
    records = []
    columns = json.loads((PREVIOUS/"expanded_fit.json").read_text())["events"][0]["columns"]
    for i,(x,y) in enumerate(zip(base,model,strict=True)):
        obs = x["turns"][0]["before"]
        assert obs==y["turns"][0]["before"]
        r = entrance(obs)
        r.update(seed=x["seed"],roll_in=len(x["roll_in"]),base=ex.objective(x),
                 model=ex.objective(y),delta=ex.objective(y)-ex.objective(x),take=False)
        a,b = work(x,r["cells"]),work(y,r["cells"])
        if a and b:
            r.update(skims=b["skims"]-a["skims"],residue=b["exit"]-a["exit"])
        if i in events:
            j,d = events[i]
            assert d["columns"]==columns
            u,v = x["turns"][j-1],y["turns"][j-1]
            assert u["before"]==v["before"]
            r.update(lock=j,take=d["take"],prediction=d["prediction"],
                     visible=u["before"]["garbage"],used_hold="Hold" in u["inputs"])
            if d["take"] and j<min(len(x["turns"]),len(y["turns"])):
                assert x["turns"][j]["before"]["board_bottom_up"]!=y["turns"][j]["before"]["board_bottom_up"]
        if not r["take"]:
            assert r["delta"]==0
        records.append(r)
    return records


def repeat_report(records,chosen,replay):
    results = []
    for k,(i,j) in enumerate(chosen):
        games = replay[4*k:4*k+4]
        ds = [ex.objective(y)-ex.objective(x) for x,y in pairs(games)]
        streams = {tuple(sorted(trajectory_queue(g["turns"]).items())) for g in games[::2]}
        assert records[i]["lock"]==j and records[i]["take"]
        results.append(dict(seed=records[i]["seed"],original=records[i]["delta"],
                            repeat=ds,distinct=len(streams)))
    return results


def advance(primary, base, model):
    return primary["interval_95"][1]<0 and model["left"][13]>=base["left"][13]


def analyze():
    live, events, chosen, replay = collect("audit")
    x,y = live[::2],live[1::2]
    rows = endpoints(x,y,events)
    ds = [r["delta"] for r in rows]
    base, model = timing(x),timing(y)
    p = ex.paired_stats(ds)
    p.update(hist=dict(Counter(ds)),saved=-sum(min(d,0) for d in ds),
             lost=sum(max(d,0) for d in ds),
             leave_one_out_range=[(sum(ds)-v)/(len(ds)-1) for v in (max(ds),min(ds))])
    groups = {k:by_field(rows,k) for k in ("hold","phase","height","cells","top_covered","roll_in")}
    crossings = {k:dict(gained=sum(r["model"]<=k<r["base"] for r in rows),
                        lost=sum(r["base"]<=k<r["model"] for r in rows)) for k in (12,13,14)}
    return dict(primary=p,advance=advance(p,base,model),base=base,model=model,
                overall=group(rows),groups=groups,crossings=crossings,
                distinct_holes=len({tuple(r["holes"]) for r in rows}),
                repeat=repeat_report(rows,chosen,replay),records=rows)


if __name__=="__main__":
    report=analyze()
    path=DATA/"summary.json"
    if sys.argv[1]=="audit":
        assert json.loads(path.read_text())==json.loads(json.dumps(report))
    else:
        ex.save(path,report)
    print({k:v for k,v in report.items() if k not in ("records","groups")})
