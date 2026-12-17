import gzip
import json
from pathlib import Path
from statistics import median

out = Path(__file__).resolve().parent
data = list(map(json.loads, gzip.decompress((out/"raw.jsonl.gz").read_bytes()).splitlines()))
rows = {(r["index"], r["turn"], r["anchor"]): r for r in data}
assert len(rows) == len(data) == 72
keys = [(i, t) for i in range(8) for t in (24, 60, 96)]
alpha = 1.6797075
summary = {}
for anchor, col in [(53,2),(73,3)]:
    counters = dict(changed_action=0, changed_top_order=0, changed_top_set=0,
                    changed_nodes=0, fixed_leaves=0, changed_leaf_min_set=0)
    errors, ratios = [], []
    for i,t in keys:
        base, arm = rows[i,t,0], rows[i,t,anchor]
        assert base["numeric"]["world"] is not None
        assert base["numeric"]["world"] == arm["numeric"]["world"]
        assert arm["numeric"]["offset"] == anchor-base["remaining"]
        for k in ("goal","skip","exact","wide","depth"):
            assert base["profile"][k] == arm["profile"][k]
        assert not base["profile"]["exact"] and not base["profile"]["skip"]
        ids = lambda r: [tuple(c[:-1]) for c in r["top"]]
        counters["changed_top_order"] += ids(base) != ids(arm)
        counters["changed_top_set"] += set(ids(base)) != set(ids(arm))
        counters["changed_action"] += base["proposal"] != arm["proposal"]
        counters["changed_nodes"] += base["nodes"] != arm["nodes"]
        ratios.append(arm["nodes"]/base["nodes"])
        leaves = base["numeric"]["leaves"]
        assert len(leaves)==64
        counters["fixed_leaves"] += len(leaves)
        best = lambda c: {j for j,v in enumerate(leaves) if v[c] == min(w[c] for w in leaves)}
        counters["changed_leaf_min_set"] += best(1) != best(col)
        errors.extend(abs(v[col]-v[1]-alpha*(anchor-base["remaining"])) for v in leaves)
    summary[anchor] = dict(counters, max_shift_error=max(errors), median_node_ratio=median(ratios),
                           node_ratio_range=[min(ratios), max(ratios)])
(out/"summary.json").write_text(json.dumps(summary, indent=2)+"\n")
