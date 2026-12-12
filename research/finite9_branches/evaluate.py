"""Whole-deal evaluation. Divergence diagnostics never control an action."""
from cohort import DATA,run,paired,summarize,cost,route,ex,json,sys
from statistics import mean


def compare(rows,ref):
    info=paired(rows,ref)
    events=[]
    for g,b in zip(rows,ref,strict=True):
        diff=cost(g)-cost(b)
        if g["finish"]==b["finish"]=="finished":
            skims=sum(t["lines"]-t["dug"] for t in g["turns"])-sum(t["lines"]-t["dug"] for t in b["turns"])
            residue=g["turns"][-1]["ordinary_cells_after"]-b["turns"][-1]["ordinary_cells_after"]
            assert 4*diff==10*skims+residue
        else:
            skims=residue=None
        for i,(u,v) in enumerate(zip(g["turns"],b["turns"]),1):
            assert u["before"]==v["before"]
            if u["inputs"]==v["inputs"]:
                continue
            a,c=[t["performance"]["searches"][0]["branches"] for t in (u,v)]
            kind=("goal" if a["known_goal_before_pimc"] or c["known_goal_before_pimc"] else
                  "finite_skip" if a["finite_pimc_skip"] else "open")
            meet=next((j for j,(x,y) in enumerate(zip(g["turns"][i:],b["turns"][i:]),i+1)
                       if x["before"]==y["before"]),None)
            events.append(dict(seed=g["seed"],lock=i,visible=u["before"]["garbage"],
                               kind=kind,meet=meet,delta=diff,skims=skims,residue=residue,
                               immediate_dug=u["dug"]-v["dug"]))
            break
    info["events"]=events
    info["breakdown"]={}
    for key in ("goal","finite_skip","open"):
        part=[e for e in events if e["kind"]==key]
        info["breakdown"][key]=dict(n=len(part),delta=sum(e["delta"] for e in part),
                                    wins=sum(e["delta"]<0 for e in part),losses=sum(e["delta"]>0 for e in part))
    return info


def summary(groups):
    report={}
    for a,rows in groups.items():
        s=summarize(rows)
        s["entry"]={t:mean(cost(g) for g in rows if g["task"]==t) for t in ("fresh9","cap9")}
        report[a]=s
        print(a,s["avg"],s["entry"],s["left"],s["cpu_per_game"],s["nodes"],s["worlds"])
    for a,b in [("progress","base"),("reserve","base"),("reserve","progress"),("world_reserve","base"),("combined","base")]:
        if a in groups and b in groups:
            p=compare(groups[a],groups[b])
            report[a+"_vs_"+b]=p
            print(a,b,p["mean"],p["ci"],p["paired"]["win_tie_loss"],p["different"],p["breakdown"])
    return report


def save(name,report,audit):
    path=DATA/(name+".json")
    if audit:
        assert json.loads(path.read_text())==json.loads(json.dumps(report))
    else:
        ex.save(path,report)


if __name__=="__main__":
    save("report",summary(run("audit")),sys.argv[1]=="audit")
