"""Prospective combination. All interventions remain driven by search scores."""
from cohort import CASES,run,sys,ex
from sampled import NEW
from evaluate import save,summary

VALID=[(t,s+i) for i in range(32) for t,s in (("fresh9",12721587001),("cap9",12759164001))]


def main(scratch):
    assert not {s for _,s in VALID}&{s for _,s in CASES+NEW}
    groups=run(scratch,"combined",VALID,("base","combined"))
    report=summary(groups)
    for k,rows in groups.items():
        counts=[t["performance"]["searches"][0]["branches"]["world_promotions"] for g in rows for t in g["turns"]]
        assert (sum(counts)>0)==(k=="combined")
        report[k].update(promoted=sum(counts),active=sum(x>0 for x in counts))
    diff=report["combined_vs_base"]
    logs={r["seed"]:r for r in diff["events"]}
    for b,g in zip(groups["base"],groups["combined"],strict=True):
        if b["seed"] in logs:
            event=logs[b["seed"]]
            i=event["lock"]-1
            x,y=b["turns"][i],g["turns"][i]
            event.update(task=b["task"],held=x["before"]["hold"],base_hold="Hold" in x["inputs"],alt_hold="Hold" in y["inputs"],
                         base_dug=x["dug"],alt_dug=y["dug"])
            print(event)
    for task in ("cap9","fresh9"):
        diff[task]=ex.paired_stats([ex.objective(y)-ex.objective(x) for x,y in
            zip(groups["base"],groups["combined"],strict=True) if x["task"]==task])
    save("combined",report,scratch=="audit")


if __name__=="__main__":
    main(sys.argv[1])
