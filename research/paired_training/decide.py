import gzip
import json
from pathlib import Path
out=Path(__file__).resolve().parent
def scores(split,arm,n):
    result=[]
    for i in range(n):
        e=json.loads(gzip.open(out/split/f"{i:03}-{arm}.gz").readlines()[-1])
        result.append(e["pieces"] if e["status"]=="finish" else 49)
    return result
if __name__=="__main__":
    scores_by_arm={a:scores("dev",a,12) for a in ("base","300","1000")}
    best=min(("300","1000"),key=lambda a:sum(scores_by_arm[a]))
    chosen=best if sum(scores_by_arm[best])<sum(scores_by_arm["base"]) else None
    (out/"decision.json").write_text(json.dumps(dict(selected=chosen,dev=scores_by_arm),indent=2)+"\n")
