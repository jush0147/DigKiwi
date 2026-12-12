"""Descriptive summary of the unchanged A/R arms only, across three panels."""
import csv
import json
import random
from pathlib import Path
from statistics import mean

folder = Path(__file__).resolve().parent
groups = {}
for panel in ("refill","width","sample64"):
    rows = list(csv.DictReader((folder.parent/panel/"games.csv").open()))
    pairs = {}
    for r in rows:
        if r["arm"] in ("A","R"):
            pair = pairs.setdefault(r["seed"],{})
            assert r["status"]=="finish" and r["arm"] not in pair
            pair[r["arm"]] = r
    assert all(set(p)=={"A","R"} for p in pairs.values())
    groups[panel] = pairs
all_pairs = [p for g in groups.values() for p in g.values()]
assert len(all_pairs)==len(set().union(*groups.values()))==52
rng = random.Random(14700)
ds = [[int(p["R"]["pieces"])-int(p["A"]["pieces"]) for p in g.values()] for g in groups.values()]
boot = sorted(sum(sum(rng.choices(d,k=len(d))) for d in ds)/52 for _ in range(10000))
report = dict(delta=mean(sum(ds,[])),ci=[boot[249],boot[9749]])
for a in ("A","R"):
    pcs = [int(p[a]["pieces"]) for p in all_pairs]
    seconds = sum(float(p[a]["cpu_s"]) for p in all_pairs)
    report[a] = dict(n=len(pcs),mean=mean(pcs),cpu_s=seconds/52,per_hour=3600*52/seconds,
        counts={k:sum(x<=k for x in pcs) for k in (161,175,180,185)})
print(report)
(folder/"pooled.json").write_text(json.dumps(report,indent=2)+"\n")
