"""Prior matched trajectories. Old strata160 combined two interventions."""
from evaluate import compare,save
from cohort import HERE,ex,sys


def old():
    rows=[r for tag in ("dev","repeat","test") for r in
          ex.load(HERE.parent/f"finite9_diversity/data/{tag}.jsonl.gz")]
    groups={k:[g for g in rows if g["variant"]==k] for k in ["known80","strata160","base"]}
    results={}
    for k in ("known80","base"):
        p=compare(groups["strata160"],groups[k])
        results[k]=dict(breakdown=p["breakdown"],events=p["events"])
        print(k,p["breakdown"])
    return results


if __name__=="__main__":
    save("history",old(),sys.argv[1]=="audit")
