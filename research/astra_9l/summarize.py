"""Paired outcomes with seed bootstrap; raw histograms include all finishes."""
import csv
from collections import Counter
import json
from pathlib import Path
import random
from statistics import mean

ROOT = Path(__file__).resolve().parent


def summarize(path):
    with path.open() as stream:
        rows = list(csv.DictReader(stream))
    arms = sorted({row["arm"] for row in rows})
    assert arms[0] == "base" and len(arms) == 2
    by_arm = {}
    metrics = {}
    for arm in arms:
        group = sorted((r for r in rows if r["arm"] == arm), key=lambda r: int(r["index"]))
        by_arm[arm] = group
        pcs = sorted(int(r["pieces"]) for r in group if r["status"] == "finish")
        metrics[arm] = dict(status=dict(Counter(r["status"] for r in group)),
                            pieces_hist=dict(sorted(Counter(pcs).items())), mean=mean(pcs),
                            p10=pcs[(len(pcs)-1)//10], cpu_game=mean(float(r["cpu_s"]) for r in group),
                            nodes_game=mean(int(r["nodes"]) for r in group))
    pairs = list(zip(*by_arm.values()))
    assert all(a["seed"] == b["seed"] for a,b in pairs)
    complete = [(a,b) for a,b in pairs if a["status"] == b["status"] == "finish"]
    diff = [int(b["pieces"])-int(a["pieces"]) for a,b in complete]
    early = [int(b["locks_to_r4"])-int(a["locks_to_r4"]) for a,b in complete]
    rng = random.Random(19013)
    # Balance the four synthetic prefix lengths in the resampling distribution.
    groups = {}
    for i,(a,b) in enumerate(complete):
        stratum = a["prefix"] if a["cohort"] in ("dev","test") else "all"
        groups.setdefault(stratum, []).append(diff[i])
    estimates = sorted(mean(x for g in groups.values() for x in rng.choices(g,k=len(g))) for _ in range(10000))
    return dict(arms=metrics, paired_difference=mean(diff), wins=sum(x<0 for x in diff),
                ties=diff.count(0), losses=sum(x>0 for x in diff), locks_to_r4_difference=mean(early),
                bootstrap95=[estimates[249], estimates[9749]])


if __name__ == "__main__":
    print(json.dumps({p.stem:summarize(p) for p in sorted(ROOT.glob("*.csv"))},indent=2))
