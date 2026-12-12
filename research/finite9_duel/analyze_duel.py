"""Keep actual-deal comparisons separate from single-turn causal diagnostics."""
from duel import DATA,CASES,ex,json,sys
from forks import study,deltas,pairs
from statistics import mean
from collections import Counter

def stats(games):
    c=[ex.objective(g) for g in games]
    return dict(n=len(c),avg=mean(c),hist=dict(Counter(c)),finish=dict(Counter(g["finish"] for g in games)),
                left={k:sum(x<=k for x in c) for k in (12,13,14)},
                cpu=sum(g["cpu_ticks"] for g in games)/100,
                peak_kib=max(g["peak_rss_kib"] for g in games),
                nodes=sum(t["nodes"] for g in games for t in g["turns"]))

def part(rows):
    return dict(base=stats(rows[::2]),alternative=stats(rows[1::2]),delta_hist=dict(Counter(deltas(rows))))

def main():
    orig,points,paired,selected,extra=study("audit")
    report=dict(original=part(orig),original_paired=ex.paired_stats(deltas(orig)),
                actual_deltas=deltas(orig),paired=part(paired),selected=[CASES[i][1] for i,l in selected])
    if extra:
        report["extra"]=part(extra)
    events=[]
    for j,(i,l) in enumerate(points):
        x,y=orig[2*i:2*i+2]
        u,v=[g["turns"][l-1] for g in (x,y)]
        holds=["Hold" in t["inputs"] for t in (u,v)]
        assert x["turns"][l]["before"]["board_bottom_up"]!=y["turns"][l]["before"]["board_bottom_up"]
        r=dict(seed=x["seed"],task=x["task"],lock=l,visible=u["before"]["garbage"],
               kind="hold" if holds[0]!=holds[1] else "placement",holds=holds,
               dug=[u["dug"],v["dug"]],pimc=u["performance"]["searches"][0]["branches"]["root_pimc_worlds"],
               actual_delta=ex.objective(y)-ex.objective(x))
        if j<12:
            rows=paired[12*j:12*j+12]
            d=deltas(rows)
            r.update(d=d,screen=mean(d[:3]),validation=mean(d[3:]),avg=mean(d))
            # Same inputs and observable history must imply the same continuation.
            meet=[]
            for a,b in pairs(rows):
                k=next((k for k,(ta,tb) in enumerate(zip(a["turns"],b["turns"]))
                        if k>=l and ta["before"]==tb["before"]),None)
                if k is not None:
                    assert [t["inputs"] for t in a["turns"][k:]]==[t["inputs"] for t in b["turns"][k:]]
                meet.append(k)
            r["meet_after"]=meet
            if (i,l) in selected[:4]:
                confirm=deltas([g for g in extra if g["seed"]==x["seed"]])
                assert len(confirm)==10
                r.update(confirm=confirm,confirm_stats=ex.paired_stats(confirm))
        print(r)
        events.append(r)
    report["events"]=events
    samples=events[:12]
    for kind in ("all","hold","placement","selected"):
        group=[r for r in samples if kind in ("all",r["kind"]) or
               (kind=="selected" and r["seed"] in report["selected"])]
        if group:
            report[kind+"_summary"]=dict(n=len(group),screen=mean(r["screen"] for r in group),
                validation=mean(r["validation"] for r in group),paired=ex.paired_stats([r["avg"] for r in group]),
                meet=sum(k is not None for r in group for k in r["meet_after"]))
    path=DATA/"summary.json"
    if sys.argv[1]=="audit":
        assert json.loads(path.read_text())==json.loads(json.dumps(report))
    else:
        ex.save(path,report)
    print({k:v for k,v in report.items() if k!="events"})

if __name__=="__main__":
    main()
