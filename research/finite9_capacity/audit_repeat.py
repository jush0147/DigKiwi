"""Report conditional action quality separately from historical class labels."""
from collections import Counter
from statistics import mean
import json
from repeat import DATA, TRAIN, ex, repeat


def summary():
    d=repeat("audit")
    scores=json.loads((DATA/"scores.json").read_text())["source7"]
    rows=ex.load(DATA/"repeat.jsonl.gz")
    report={"cpu":sum(r["cpu_ticks"] for r in rows)/100,
            "finish":dict(Counter(f["finish"] for r in rows for l in r["labels"] for f in l["rollouts"]))}
    cases={}
    for s,delta in d.items():
        p=TRAIN[s]
        cases[s]=dict(positive=p["positive"],screen=mean(p["screen"]),
                      confirm=mean(p["confirm"]) if p["confirm"] else None,
                      new=mean(delta),deltas=delta,win_tie_loss=ex.paired_stats(delta)["win_tie_loss"])
    report["cases"]=cases
    for group,subset in [("positive",[s for s in d if TRAIN[s]["positive"]]),
                         ("no_confirmation",[s for s in d if not TRAIN[s]["confirm"]]),
                         ("other_confirmed",[s for s in d if TRAIN[s]["confirm"] and not TRAIN[s]["positive"]])]:
        report[group]={"count":len(subset),"new_mean":mean(mean(d[s]) for s in subset),
                       "gain_at_least_half":sum(mean(d[s])<=-0.5 for s in subset)}
    report["oof_on_new_tails"]={}
    for m in next(iter(scores.values()))["scores"]:
        picked=[s for s in d if scores[s]["scores"][m]>0]
        report["oof_on_new_tails"][m]={"picked":picked,"delta_per_case":sum(mean(d[s]) for s in picked)/len(d)}
    ex.save(DATA/"repeat_summary.json",report)
    for s,c in cases.items():
        print(s,c["positive"],c["screen"],c["confirm"],c["new"],c["win_tie_loss"])
    print({k:v for k,v in report.items() if k!="cases"})


if __name__=="__main__":
    summary()
