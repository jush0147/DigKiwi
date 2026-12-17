"""Exploratory pooling, only for the two unchanged models across the last two panels."""
import gzip
import json
import hashlib
from multi_run import folder as previous
from reg_run import weights,folder
from pair_eval import compare

if __name__=="__main__":
    digest = hashlib.sha256(weights["small"].read_bytes()).hexdigest()
    seen = set()
    base,small = [],[]
    for root in (previous,folder):
        for i in range(96):
            for name,group in (("base",base),("small",small)):
                with gzip.open(root/"test"/f"{i:03}-{name}.gz") as f:
                    meta,*steps,end = map(json.loads,f)
                assert end["status"]=="finish" and end["pieces"]==len(steps)
                if name=="base":
                    k = meta["args"][0]
                    assert k not in seen
                    seen.add(k)
                else:
                    assert meta["args"][0]==k and meta["sha256"]==digest
                group.append(dict(cpu=meta["cpu_s"],cost=len(steps),paths=[x["path"] for x in steps]))
    summary = compare(small,base)
    summary.pop("delta")
    for name,group in (("base",base),("small",small)):
        summary[name] = dict(total=sum(x["cost"] for x in group),le12=sum(x["cost"]<=12 for x in group),
                             le13=sum(x["cost"]<=13 for x in group))
    print(summary)
    (folder/"history.json").write_text(json.dumps(summary,indent=2)+"\n")
