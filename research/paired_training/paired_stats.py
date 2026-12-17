"""Seed-paired descriptive comparisons, with resampling over whole 9L races."""
import gzip
import json
import random
from pathlib import Path
from statistics import mean, median

out = Path(__file__).resolve().parent
choice = json.loads((out / "decision.json").read_text())["selected"]
assert choice

def read(index, arm):
    with gzip.open(out / "final" / f"{index:03}-{arm}.gz") as f:
        header, *turns, end = map(json.loads, f)
    usage = header["usage"]
    return dict(seed=header["args"][0], pieces=end["pieces"], status=end["status"],
                cpu=usage["user_s"] + usage["system_s"], rss=usage["peak_kib"],
                nodes=sum(row["nodes"] for row in turns),
                states=[tuple(tuple(row[k]) if isinstance(row[k],list) else row[k]
                              for k in ("g","rows","deadline","cur","hold","q","mask","draws"))
                        for row in turns])

pairs = [(read(i,"base"), read(i,choice)) for i in range(200)]
assert all(a["seed"] == b["seed"] for a,b in pairs)
assert len({a["seed"] for a,b in pairs}) == len(pairs)
def cost(run):
    return run["pieces"] if run["status"] == "finish" else 49

delta = [cost(b) - cost(a) for a,b in pairs]
rng = random.Random(20261211)
means = sorted(mean(rng.choices(delta,k=len(delta))) for _ in range(10000))
result = dict(delta_mean=mean(delta), paired_bootstrap_95=[means[249],means[9749]],
              delta_distribution={d:delta.count(d) for d in sorted(set(delta))})
# First observable difference after a lock. Input strings can differ yet leave
# exactly the same state, especially when a rotation or shift is redundant.
first_difference = {}
for a,b in pairs:
    state_index = next((t for t,(x,y) in enumerate(zip(a["states"],b["states"])) if x != y), None)
    if state_index is None:
        bucket = "same observed path"
    else:
        assert state_index > 0
        bucket = str(a["states"][state_index-1][0])
    first_difference[bucket] = first_difference.get(bucket,0)+1
result["first_changed_lock_by_garbage_before_lock"] = first_difference
for j,arm in enumerate(("base",choice)):
    runs=[pair[j] for pair in pairs]
    seconds=sum(r["cpu"] for r in runs)
    result[arm]=dict(cpu_per_game=seconds/len(runs),cpu_per_lock=seconds/sum(r["pieces"] for r in runs),
                     median_peak_kib=median(r["rss"] for r in runs),max_peak_kib=max(r["rss"] for r in runs))
(out/"paired-stats.json").write_text(json.dumps(result,indent=2)+"\n")
