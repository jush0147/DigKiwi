"""Can pre-rollout information prioritize a fixed number of extra queries?"""
from itertools import combinations
from statistics import mean
import json
from fit_worlds import TRAIN, CHECK, DATA, SCORES, ARMS, ex, features, np


def audit():
    def rating(w):
        return int((75*int(sum(w)/4)+25*max(w))/100)
    checked=0
    for q in SCORES:
        a,*others=q["candidates"]
        for b in others:
            if a["sampled"] and b["sampled"]:
                checked+=1
                assert rating(b["sampled"][1])-rating(a["sampled"][1])==b["rating"]-a["rating"]
                x,y=features(a,b),features(b,a)
                assert (x is None and y is None) or np.allclose(x,-y)
    assert checked==325


def heldout_gain(row):
    # Enumerate two common suffixes used to select a move. Test exclusively
    # on other suffixes. One mean per source despite overlapping splits.
    delta=np.array([c["delta"] for c in row["candidates"]])
    results=[]
    for pair in combinations(range(delta.shape[1]),2):
        screen=delta[:,pair].mean(axis=1)
        idx=screen.argmin() if screen.min()<=-0.5 else 0
        results.append(float(np.delete(delta[idx],pair).mean()))
    return mean(results)


def run():
    audit()
    oof=json.loads((DATA/"predictions.json").read_text())
    result={}
    for tag,rows,offset,budget in [("cv",TRAIN,0,40),("legacy16",CHECK,200,4)]:
        payoff={i:heldout_gain(r) for i,r in enumerate(rows,offset)}
        result[tag]={"all_average":mean(payoff.values())}
        for arm in ARMS:
            pred=oof[arm][tag]["records"]
            # Ascending minimum predicted cost. Tie-break independent of labels.
            order=sorted(pred,key=lambda r:(min(r["estimates"],default=float("inf")),r["index"]))
            ids=[r["index"] for r in order[:budget]]
            assert all(r["estimates"] for r in order[:budget])
            result[tag][arm]=dict(indices=ids,queried_mean=mean(payoff[i] for i in ids),
                                  full_mean=sum(payoff[i] for i in ids)/len(rows),
                                  values=[payoff[i] for i in ids])
    ex.save(DATA/"allocation.json",result)
    for t,entry in result.items():
        print(t,entry["all_average"],{a:entry[a]["queried_mean"] for a in ARMS})


if __name__=="__main__":
    run()
