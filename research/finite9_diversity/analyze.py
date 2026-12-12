"""Frozen per-entrance selector, held-out throughput and offline complementarity."""
from collect9 import DATA,ARMS,collect,stats,ex,json,sys,trajectory_queue
from statistics import mean
from collections import Counter
from itertools import combinations

def split(rows):
    return {a:[g for g in rows if g["variant"]==a] for a in ARMS}


def route(g):
    return [u["inputs"] for u in g["turns"]]


def cost(g):
    return ex.objective(g)


def paired(alt,base):
    assert [g["seed"] for g in alt]==[g["seed"] for g in base]
    deltas=[cost(g)-cost(b) for g,b in zip(alt,base)]
    groups=[[d for d,g in zip(deltas,alt) if g["task"]==t] for t in ("fresh9","cap9")]
    ratio=sum(g["cpu_ticks"] for g in alt)/sum(g["cpu_ticks"] for g in base)
    return dict(deltas=deltas,mean=mean(deltas),ci=ex.intervals(groups),paired=ex.paired_stats(deltas),
                cpu_ratio=ratio,different=sum(route(g)!=route(b) for g,b in zip(alt,base)),
                first=sum(route(g)[0]!=route(b)[0] for g,b in zip(alt,base)))


def summarize(group):
    s=stats(group)
    for k in ("switches","changed","multiple","by_visible"):
        del s[k]
    searches=[t["performance"]["searches"][0] for g in group for t in g["turns"]]
    s["worlds"]=dict(Counter(q["branches"]["root_pimc_worlds"] for q in searches))
    phases=Counter()
    for q in searches:
        for p in q["phases"]:
            phases[p["phase"]]+=p["cpu_ns"]
    s["phase_cpu_s"]={k:v/1e9 for k,v in phases.items()}
    return s


def entry(g):
    # Visible only. Fresh9 starts with no ordinary cells.
    board=g["turns"][0]["before"]["board_bottom_up"]
    return "stack" if any(c not in "G." for row in board for c in row) else "empty"


def freeze():
    a=split(collect("dev","audit"))
    b=split(collect("repeat","audit"))
    report={}
    for arm in ARMS:
        for u,v in zip(a[arm],b[arm],strict=True):
            assert u["turns"][0]["before"]==v["turns"][0]["before"]
            assert route(u)[0]==route(v)[0]
            assert trajectory_queue(u["turns"])!=trajectory_queue(v["turns"])
            for x,y in zip(u["turns"],v["turns"]):
                if x["before"]!=y["before"]:
                    break
                assert x["inputs"]==y["inputs"]
        report[arm]=[summarize(a[arm]),summarize(b[arm])]
    # Offline: replay the winning policy on a different deal with the same observation.
    picked=[min(ARMS,key=lambda arm:cost(a[arm][i])) for i in range(len(a["base"]))]
    report["replay"]=dict(arms=picked,initial=paired([a[k][i] for i,k in enumerate(picked)],a["base"]),
                          repeat=paired([b[k][i] for i,k in enumerate(picked)],b["base"]))
    rule={}
    for key in ("empty","stack"):
        pool={k:[g for g in a[k]+b[k] if entry(g)==key] for k in ARMS}
        assert all(len(g)==16 for g in pool.values())
        scores={k:mean(map(cost,g)) for k,g in pool.items()}
        # Fastest policy within 0.25 locks of baseline, measured by search nodes.
        rule[key]=min((k for k in ARMS if scores[k]<=scores["base"]+.25),
                      key=lambda k:sum(t["nodes"] for g in pool[k] for t in g["turns"]))
        print(key,scores,rule[key])
    report["rule"]=rule
    print("replay",[(key,report["replay"][key]["mean"]) for key in ("initial","repeat")])
    return report


def evaluate():
    rule=json.loads((DATA/"frozen.json").read_text())["rule"]
    groups=split(collect("test","audit"))
    base=groups["base"]
    groups["selector"]=[groups[rule[entry(g)]][i] for i,g in enumerate(base)]
    report={}
    for arm,rows in groups.items():
        s=summarize(rows)
        s["entry"]={k:mean(cost(g) for g in rows if entry(g)==k) for k in rule}
        s.update(paired(rows,base))
        report[arm]=s
        print(arm,s["avg"],s["left"],s["cpu_per_game"],s["ci"],s["paired"]["win_tie_loss"])
    report["pairwise"]={a+"_"+b:paired(groups[a],groups[b]) for a,b in combinations(ARMS,2)}
    labels=[{k:cost(groups[k][i]) for k in ARMS} for i in range(len(base))]
    best=[min(row.values()) for row in labels]
    report["offline"]=dict(mean=mean(best),histogram=dict(Counter(best)),improved=sum(x<cost(b) for x,b in zip(best,base)),
        unique={k:sum(row[k]<min(row[j] for j in ARMS if j!=k) for row in labels) for k in ARMS})
    print(report["offline"])
    return report


if __name__=="__main__":
    mode=sys.argv[1]
    data=freeze() if mode=="freeze" else evaluate()
    path=DATA/("frozen.json" if mode=="freeze" else "results.json")
    if "audit" in sys.argv[2:]:
        assert json.loads(path.read_text())==json.loads(json.dumps(data))
    else:
        ex.save(path,data)
