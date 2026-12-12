"""Audit every decision and report both entrance-level and within-entrance differences."""
from hold_pairs import CASES,DATA,ex,checksum,audit_game,trajectory_queue,json,sys,suffix,N
from verify import nominate
from collections import Counter
from statistics import mean

def stats(games):
    costs=[ex.objective(g) for g in games]
    return dict(n=len(costs),avg=mean(costs),hist=dict(Counter(costs)),finish=dict(Counter(g["finish"] for g in games)),
                left={k:sum(x<=k for x in costs) for k in (12,13,14)},
                cpu=sum(g["cpu_ticks"] for g in games)/100,
                peak_kib=max(g["peak_rss_kib"] for g in games),
                nodes=sum(t["nodes"] for g in games for t in g["turns"]))

def main():
    assert checksum(ex.ROOT/"models/spatial_bc4.txt")==ex.PLAN["bc4_sha256"]
    rows=ex.load(DATA/"games.jsonl.gz")
    extra=ex.load(DATA/"extra.jsonl.gz")
    entrances=json.loads((DATA/"entrances.json").read_text())
    selected=nominate(rows)
    follow=dict(selected[:4])
    assert len(rows)==2*N*len(CASES) and len(extra)==20*len(follow)
    record=[]
    for i,(task,s) in enumerate(CASES):
        games=[r for r in rows+extra if r["seed"]==s]
        before=entrances[i]
        base,alt=games[:2]
        use="Hold" in base["turns"][0]["inputs"]
        other="only_current" if use else "only_hold"
        deltas=[]
        reunions=[]
        assert len(games)==2*(N+10*(i in follow))
        for j,(x,y) in enumerate(zip(games[::2],games[1::2],strict=True)):
            stream={}
            for g,ref,name in ((x,base,"base"),(y,alt,other)):
                assert (g["task"],g["variant"],g["suffix"])==(task,name,suffix(i,j))
                assert g["reveal"]=="atomic" and g["profile"]=="screen"
                assert audit_game(g)[0]==before
                assert [t["inputs"] for t in g["roll_in"]]==[t["inputs"] for t in base["roll_in"]]
                assert g["turns"][0]["inputs"]==ref["turns"][0]["inputs"]
                for idx,p in trajectory_queue(g["turns"]).items():
                    assert stream.setdefault(idx,p)==p
                for t in g["turns"]:
                    b=t["performance"]["searches"][0]["branches"]
                    assert not b["wide_endgame"] and not b["dedicated_endgame"] and not t["added"]
                    assert b["beam_width"]==80 and b["root_pimc_worlds"] in (0,4)
                    assert b["planned_remaining"]==b["branch_remaining"]==b["actual_remaining"]==t["before"]["garbage"]
            assert ("Hold" in y["turns"][0]["inputs"])!=use
            deltas.append(ex.objective(y)-ex.objective(x))
            meet=next((k for k,(a,b) in enumerate(zip(x["turns"],y["turns"])) if k and a["before"]==b["before"]),None)
            if meet is not None:
                assert deltas[-1]==0
                assert [t["inputs"] for t in x["turns"][meet:]]==[t["inputs"] for t in y["turns"][meet:]]
            reunions.append(meet)
        r=dict(seed=s,task=task,held=before["hold"],use=use,delta=deltas,meet_after=reunions,
               screen=mean(deltas[:3]),validation=mean(deltas[3:6]),overall=mean(deltas[:6]))
        if i in follow:
            r["extra"]=ex.paired_stats(deltas[6:])
        print(s,before["hold"],use,deltas,r.get("extra",""))
        record.append(r)
    report=dict(records=record,base=stats(rows[::2]),opposite=stats(rows[1::2]),nominees=[CASES[i][1] for i,_ in selected])
    if extra:
        report.update(extra_base=stats(extra[::2]),extra_opposite=stats(extra[1::2]))
    for name,group in [("all",record),("selected",[record[i] for i,_ in selected])]+[
            (f"held_{h}_used_{u}",[r for r in record if bool(r["held"])==h and r["use"]==u])
            for h in (False,True) for u in (False,True)]:
        if group:
            report[name]=dict(n=len(group),screen=mean(r["screen"] for r in group),
                              validation=mean(r["validation"] for r in group),
                              overall=ex.paired_stats([r["overall"] for r in group]))
            print(name,report[name])
    report["meet_after"]=dict(Counter(str(m) for r in record for m in r["meet_after"][:6]))
    report["cost_delta"]=dict(Counter(d for r in record for d in r["delta"][:6]))
    report["by_half"]=[dict(Counter(d for r in record for d in r["delta"][k:k+3])) for k in (0,3)]
    # Exploratory: one favorable deal labels the move, score it on the other five.
    wins=[(d,mean(ds[:k]+ds[k+1:])) for r in record for ds in [r["delta"][:6]]
          for k,d in enumerate(ds) if d<0]
    if wins:
        report["single_win"]={"labels":len(wins),"sources":sum(min(r["delta"][:6])<0 for r in record),
            "on_label":mean(x for x,y in wins),"on_other":mean(y for x,y in wins),
            "better_on_other":sum(y<0 for x,y in wins)}
    path=DATA/"summary.json"
    if sys.argv[1]=="audit":
        assert json.loads(path.read_text())==json.loads(json.dumps(report))
    else:
        ex.save(path,report)

if __name__=="__main__":
    main()
