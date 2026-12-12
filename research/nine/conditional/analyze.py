"""Analyze fixed-state effects with stratified paired resampling over continuations."""
import gzip
import json
from collections import Counter
from random import Random
from statistics import mean
from experiment import cases, here, plan, ranking


def describe(rows):
    return dict(scores=dict(sorted(Counter(x["score"] for x in rows).items())),
                finished=sum(x["status"]=="finish" for x in rows),
                mean=mean(x["score"] for x in rows),
                le13=sum(x["score"]<=13 for x in rows),
                cpu_s=sum(x["cpu_s"] for x in rows),nodes=sum(x["nodes"] for x in rows))


def summarize(rows, ids):
    groups = []
    for i in ids:
        a = {x["j"]:x["score"] for x in rows if x["i"]==i and x["arm"]=="original"}
        b = {x["j"]:x["score"] for x in rows if x["i"]==i and x["arm"]=="alternative"}
        assert a.keys()==b.keys()
        groups.append([b[j]-a[j] for j in sorted(a)])
    d = sum(groups,[])
    rng = Random(111104)
    boot = sorted(sum(sum(rng.choices(g,k=len(g))) for g in groups)/len(d) for _ in range(20000))
    return dict(original=describe([x for x in rows if x["i"] in ids and x["arm"]=="original"]),
                alternative=describe([x for x in rows if x["i"] in ids and x["arm"]=="alternative"]),
                deltas=d, mean_delta=mean(d), interval=[boot[499],boot[19499]],
                wins=sum(x<0 for x in d),ties=d.count(0),losses=sum(x>0 for x in d))


def audit():
    matches = 0
    root_lists = json.loads(gzip.decompress((here.parent/"loss/roots.json.gz").read_bytes()))
    for i in cases:
        _,_,n,_,_ = plan(i,-1)
        distinct = set()
        options = [("original", ranking[i]["original"]["id"]),
                   ("alternative", ranking[i]["witness"]["id"])]
        if i==161:
            options.append(("second",json.loads((here/"shortlist.json").read_text())[1]["id"]))
        for arm,chosen in options:
            observed = {}
            root = root_lists[str(i)][n-1][chosen]
            assert chosen==root["id"]
            for j in range(12):
                with gzip.open(here/"raw"/f"{i}-{j}-{arm}.gz") as f:
                    header,*turns,end = map(json.loads,f)
                assert header["stream"]==plan(i,j)[3]
                distinct.add(header["stream"])
                assert turns[n]["rows"]==root["rows"]
                assert turns[n-1]["path"].startswith("[Hold")==root["swap"]
                for t in turns[n:]:
                    # Equal history in the same arm implies identical legal input.
                    prefix = header["stream"][:t["draws"]]
                    k = (t["turn"],prefix)
                    if k in observed:
                        assert observed[k]==t
                        matches += 1
                    observed[k] = t
        assert len(distinct)==12
    return matches


if __name__=="__main__":
    out = {"same_history_checks":audit()}
    for phase in ("pilot","validation"):
        rows = json.loads((here/f"{phase}.json").read_text())
        assert len(rows)==(32 if phase=="pilot" else 64)
        out[phase]={str(i):summarize(rows,[i]) for i in cases}
        out[phase]["risk_reversals"]=summarize(rows,[188,254])
        out[phase]["all"]=summarize(rows,cases)
        # Exploratory replacement after checking #161's other offline witnesses.
        extra = json.loads((here/"second.json").read_text())
        paired = [x for x in rows if x["i"]!=161 or x["arm"]=="original"]
        paired.extend(dict(x,arm="alternative") for x in extra if x["j"] in {r["j"] for r in rows})
        out[phase]["161_second"]=summarize(paired,[161])
        out[phase]["all_shortlisted"]=summarize(paired,cases)
        for k,s in out[phase].items():
            print(phase,k,s["original"]["mean"],s["alternative"]["mean"],
                  s["wins"],s["ties"],s["losses"],s["interval"])
    (here/"summary.json").write_text(json.dumps(out,indent=2)+"\n")
