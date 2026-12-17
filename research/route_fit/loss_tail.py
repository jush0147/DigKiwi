"""Offline diagnostic: earliest six-lock public finish on each played trajectory."""
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
import gzip
import json
from pathlib import Path
import sys

from loss_run import weights,folder,n_test,key
sys.path.insert(0,str(folder.parents[1]/"route_bank"))
from mine import run,game,solver,public


def inspect(task):
    i,arm = task
    meta,*turns,end = map(json.loads,gzip.open(folder/"test"/f"{i:03}-{arm}.gz"))
    assert meta["args"][0]==key(i)
    result = dict(index=i,arm=arm,queries=[])
    for t,row in enumerate(turns):
        if row["g"]>6 or not row["hold"] or set(row["deadline"])!={" "}:
            continue
        obs = {k:row[k] for k in public}
        proof = json.loads(run([solver,"--bounded-finish"],dict(obs,disable_roof=True)))
        result["queries"].append(dict(turn=t+1,**proof))
        if proof["route"]:
            keys = proof["route"]
            total = t+len(keys)
            run([game,"--replay-finite-route"],dict(seed=key(i),prefix=[r["path"] for r in turns[:t]],
                                                  suffix=keys,shorter=total))
            if end["status"]=="finish" and not any(x[1]=="UNKNOWN" for x in proof["tests"]):
                assert total<=len(turns)
                result.update(saved=len(turns)-total,finish=total)
            break
    return result


if __name__=="__main__":
    with ThreadPoolExecutor(4) as pool:
        records = list(pool.map(inspect,[(i,a) for i in range(n_test) for a in weights]))
    with gzip.GzipFile(folder/"tails.jsonl.gz","wb",mtime=0) as f:
        for row in records:
            f.write(json.dumps(row).encode()+b"\n")
    report = {}
    for a in weights:
        group = [r for r in records if r["arm"]==a]
        queries = [q for r in group for q in r["queries"]]
        report[a] = dict(n=len(group),undetermined=sum("saved" not in r for r in group),
                         savings=Counter(r["saved"] for r in group if "saved" in r),
                         total_saved=sum(r.get("saved",0) for r in group),
                         unknown=sum("UNKNOWN" in str(q["tests"]) for q in queries),
                         queries=len(queries),cpu_s=sum(q["cpu_us"] for q in queries)/1e6)
    (folder/"tails.json").write_text(json.dumps(report,indent=2)+"\n")
    print(report)
