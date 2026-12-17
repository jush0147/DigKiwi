"""Exploratory pooled comparison of the two unchanged arms across panels."""
import gzip
import json
import hashlib
from multi_run import weights,folder,out
from pair_eval import compare

if __name__=="__main__":
    seen = set()
    digest = hashlib.sha256(weights["v1"].read_bytes()).hexdigest()
    base,first = [],[]
    by_panel = {}
    for root,n,label in [(out,64,"trained"),(out/"v2",64,"v1"),(folder,96,"v1")]:
        start = len(base)
        for i in range(n):
            for arm,group in (("base",base),(label,first)):
                with gzip.open(root/"test"/f"{i:03}-{arm}.gz") as f:
                    meta,*steps,end = map(json.loads,f)
                assert end["status"]=="finish" and end["pieces"]==len(steps)
                if arm=="base":
                    k = meta["args"][0]
                    assert k not in seen
                    seen.add(k)
                else:
                    assert meta["args"][0]==k and meta["sha256"]==digest
                group.append(dict(cpu=meta["cpu_s"],cost=len(steps),paths=[x["path"] for x in steps]))
        by_panel[root.name] = sum(x["cost"]-y["cost"] for x,y in zip(first[start:],base[start:]))
    summary = compare(first,base)
    summary.pop("delta")
    summary.update(panel_totals=by_panel,n=len(seen))
    print(summary)
    (folder/"history.json").write_text(json.dumps(summary,indent=2)+"\n")
