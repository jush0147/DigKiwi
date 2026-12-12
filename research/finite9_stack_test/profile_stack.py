"""Descriptive comparison with the sources which motivated the new test."""
from collections import Counter
from statistics import mean
import json
import sys

from stack_test import HERE, DATA, PREVIOUS, WEIGHTS, ex, pairs
from analyze_stack import entrance
from collect_replica import event


def prior_rows():
    weights = json.loads(WEIGHTS.read_text())
    for path in [PREVIOUS/"valid.jsonl.gz", HERE.parent/"finite9_replication/data/actual.jsonl.gz",
                 HERE.parent/"finite9_frozen19/data/live.jsonl.gz"]:
        for x,y in pairs(ex.load(path)):
            if x["task"]!="cap9":
                continue
            r=entrance(x["turns"][0]["before"])
            if y["arm"]=="always":
                f=event(x,y)
                take=bool(f and sum(a*b for a,b in zip(f["diff"],weights,strict=True))<0)
            else:
                assert y["arm"]=="expanded"
                take=any(t.get("placement",{}).get("take") for t in y["turns"])
            z=y if take else x
            r.update(seed=x["seed"],take=take,delta=ex.objective(z)-ex.objective(x),
                     skims=sum(t["lines"]-t["dug"] for t in z["turns"])-
                           sum(t["lines"]-t["dug"] for t in x["turns"]),
                     residue=z["turns"][-1]["ordinary_cells_after"]-x["turns"][-1]["ordinary_cells_after"])
            yield r


def profile(rows):
    chosen=[r for r in rows if r["take"]]
    heights = {h:dict(n=sum(r["height"]==h for r in rows),accepted=sum(r["height"]==h for r in chosen),delta=sum(r["delta"] for r in rows if r["height"]==h)) for h in sorted({r["height"] for r in rows})}
    result=dict(by_height=heights,n=len(rows),taken=len(chosen),mean_cells=mean(r["cells"] for r in rows),
                mean_height=mean(r["height"] for r in rows),
                empty_hold=sum(r["hold"]=="empty" for r in rows),
                top_covered=sum(r["top_covered"] for r in rows),
                total_delta=sum(r["delta"] for r in rows))
    if chosen and all("skims" in r for r in chosen):
        skims=sum(r["skims"] for r in chosen)
        residue=sum(r["residue"] for r in chosen)
        assert skims*10+residue==4*result["total_delta"]
        result.update(total_skims=skims,total_residue=residue,
                      skim_hist=dict(Counter(r["skims"] for r in chosen)),
                      per_take=mean(r["delta"] for r in chosen))
    return result


def main():
    current=json.loads((DATA/"summary.json").read_text())["records"]
    past=list(prior_rows())
    assert len({r["seed"] for r in past+current})==220
    historical=profile(past)
    assert historical["n"]==100 and historical["total_delta"]==-21
    return dict(historical=historical, current=profile(current))


if __name__=="__main__":
    result=main()
    print(result)
    path=DATA/"context.json"
    if sys.argv[1]=="audit":
        assert json.loads(path.read_text())==json.loads(json.dumps(result))
    else:
        ex.save(path,result)
