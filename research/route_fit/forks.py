"""Compare demonstration and original afterstates at their first divergence."""
import gzip
import json
import sys
from pathlib import Path

import numpy as np
from fit import bank, out, features, dense, w3, b3


def routes(name):
    with gzip.open(bank / (name + ".jsonl.gz")) as f:
        return {r["index"]: r["steps"] for r in map(json.loads, f)}


def action(s):
    return s["swap"], s["after_rows"], s["after_g"]


def analyze(model=out/"route-v1.txt", folder=out):
    demo, base = routes("routes"), routes("originals")
    records, batch = [], []
    for i, steps in base.items():
        t = next(j for j,(a,b) in enumerate(zip(steps,demo[i])) if action(a)!=action(b))
        a, b = steps[t], demo[i][t]
        assert a["obs"] == b["obs"]
        records.append(dict(index=i, turn=t+1, extra_preview="placement_obs" in b))
        # features ignores the last element and costs are unused here.
        batch.append(dict(pieces=3, steps=[a,b,None]))
    z,h,base_score,start,y,_,_ = features(Path(sys.argv[1])/"known_window", batch)
    lines = model.read_text().splitlines()
    new_dense = np.fromstring(lines[5], sep=" ")
    new_w3 = np.fromstring(lines[-1], sep=" ")
    def sat(x):
        return x/(1+abs(x)/5)
    trained = base_score + z@(new_dense-dense) + sat(h@new_w3+b3)-sat(h@w3+b3)
    ends = list(start[1:])+[len(base_score)]
    for k, row in enumerate(records):
        j = 2*k
        for name, scores in (("base",base_score),("trained",trained)):
            candidates = scores[start[j]:ends[j]]
            np.testing.assert_array_equal(candidates,scores[start[j+1]:ends[j+1]])
            a,b = scores[y[j:j+2]]
            row[name+"_gap"] = float(b-a)
            row[name+"_rank"] = 1+int(sum(candidates<b))
    assert len(records)==348
    (folder/"forks.json").write_text(json.dumps(records,indent=2)+"\n")


if __name__ == "__main__":
    if sys.argv[2:] == ["v2"]:
        analyze(out/"v2/route-v2.txt", out/"v2")
    else:
        analyze()
