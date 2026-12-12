"""Report a single primary comparison, then diagnostic decision-level controls."""
import json
import sys
from statistics import mean

from frozen import collect, DATA, PREVIOUS, ex, check_pair
from analyze_replica import timing, paired_report, stats
from selection import matched_choice


def gate(primary, base, model):
    return primary["ci"][1] < 0 and model["left"][13] >= base["left"][13]


def decision_details(base, always, events):
    details = []
    columns = json.loads((PREVIOUS/"expanded_fit.json").read_text())["events"][0]["columns"]
    for i,(j,d) in events.items():
        x,y = base[i],always[i]
        assert check_pair(x,y)==j and d["columns"]==columns
        u,v = x["turns"][j-1], y["turns"][j-1]
        hold = "Hold" in u["inputs"]
        assert hold==("Hold" in v["inputs"])
        obs = u["before"]
        q = obs["current_and_next_five"]
        if j<min(len(x["turns"]),len(y["turns"])):
            assert x["turns"][j]["before"]["board_bottom_up"]!=y["turns"][j]["before"]["board_bottom_up"]
        delta = ex.objective(y)-ex.objective(x)
        r = dict(seed=x["seed"],task=x["task"],lock=j,visible=obs["garbage"],
                 piece=(obs["hold"] or q[1]) if hold else q[0],used_hold=hold,
                 dug=[u["dug"],v["dug"]],score=d["prediction"],take=d["take"],
                 delta=delta,model_delta=delta if d["take"] else 0)
        if x["finish"]==y["finish"]=="finished":
            def skim(g):
                return sum(t["lines"]-t["dug"] for t in g["turns"])
            r["skim_delta"] = skim(y)-skim(x)
            r["exit_delta"] = y["turns"][-1]["ordinary_cells_after"]-x["turns"][-1]["ordinary_cells_after"]
            assert 4*delta==10*r["skim_delta"]+r["exit_delta"]
        details.append(r)
    return details


def calibration(events):
    result = {}
    for name,take in (("accepted",True),("rejected",False)):
        part = [r for r in events if r["take"]==take]
        if part:
            result[name] = dict(n=len(part),predicted=mean(r["score"] for r in part),
                                actual=mean(r["delta"] for r in part),
                                better=sum(r["delta"]<0 for r in part),
                                worse=sum(r["delta"]>0 for r in part))
    if events:
        result["mse"] = mean((r["score"]-r["delta"])**2 for r in events)
        result["zero_mse"] = mean(r["delta"]**2 for r in events)
    return result


def hindsight(base, always, model):
    # Diagnostic only: choosing after seeing the deal is not legal play.
    costs = [[ex.objective(g) for g in group] for group in (base,always,model)]
    original, alternative, learned = costs
    best = [min(x,y) for x,y in zip(original,alternative,strict=True)]
    return dict(maximum_total_saving=sum(original)-sum(best),
                missed_savings=sum(b-a for a,b,c in zip(alternative,original,learned,strict=True)
                                   if a<b and c==b),
                accepted_losses=sum(max(0,c-b) for b,c in zip(original,learned,strict=True)),
                tail={k:dict(possible=sum(a<=k<b for a,b in zip(alternative,original,strict=True)),
                             obtained=sum(c<=k<b for c,b in zip(learned,original,strict=True)),
                             lost=sum(b<=k<c for c,b in zip(learned,original,strict=True)))
                      for k in (12,13,14)})


def analyze():
    rows,events,always = collect("audit")
    base,model = rows[::2],rows[1::2]
    p = paired_report(base, model)
    report = dict(primary=p, base=timing(base),model=timing(model),
                  deltas=[ex.objective(y)-ex.objective(x) for x,y in zip(base,model,strict=True)])
    report["advance"] = gate(p,report["base"],report["model"])
    if always is not None:
        s = stats(always)
        for key in ("cpu","nodes","peak_kib"):
            del s[key]
        details = decision_details(base,always,events)
        report.update(hindsight=hindsight(base,always,model),
                      always=s,always_vs_base=paired_report(base,always),
                      model_vs_always=paired_report(always,model),events=details,
                      selection=matched_choice(details),calibration=calibration(details))
    return report


if __name__=="__main__":
    report = analyze()
    file = DATA/"report.json"
    if sys.argv[1]=="audit":
        assert json.loads(file.read_text())==json.loads(json.dumps(report))
    else:
        ex.save(file,report)
    for k,v in report.items():
        if k not in ("deltas","events"):
            print(k,v)
