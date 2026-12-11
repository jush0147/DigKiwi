"""Summarize retained training data and paired complete finite-race results."""
from collections import Counter
import gzip
import json
from pathlib import Path
from statistics import mean, median
from decide import scores

out = Path(__file__).resolve().parent

def load(path):
    with gzip.open(path) as records:
        return list(map(json.loads, records))

def results(split, n, arms):
    base = scores(split, "base", n)
    report = {}
    for arm in arms:
        runs = [load(out / split / f"{i:03}-{arm}.gz") for i in range(n)]
        costs = scores(split, arm, n)
        delta = [v-b for v,b in zip(costs,base)]
        nodes = sum(row["nodes"] for run in runs for row in run[1:-1])
        usages = [run[0]["usage"] for run in runs if "usage" in run[0]]
        report[arm] = dict(games=n,finished=sum(r[-1]["status"]=="finish" for r in runs),
            total=sum(costs),avg=mean(costs),median=median(costs),distribution=dict(sorted(Counter(costs).items())),
            wins=sum(d<0 for d in delta),ties=delta.count(0),losses=sum(d>0 for d in delta),
            nodes=nodes, profiles=len(usages),
            cpu_s=sum(u["user_s"]+u["system_s"] for u in usages) if usages else None)
    return report

pairs = load(out / "pairs-1000.jsonl.gz")
blocks = [r for p in sorted((out/"labels").glob("*.gz")) for r in load(p)]
summary = dict(attempts=len(blocks), label_cpu_s=sum(r["cpu_us"] for r in blocks)/1e6,
    sources=len({r["source"] for r in pairs}), rows=dict(Counter(r["label"]["public"]["g"] for r in pairs)),
    budget=dict(Counter(r["label"]["budget"] for r in pairs)),
    dev=results("dev",12,("base","300","1000")),
    quick=results("quick",12,("base","300","1000")))
choice = json.loads((out/"decision.json").read_text())["selected"]
if choice:
    summary["final"]=results("final",200,("base",choice))
(out/"results.json").write_text(json.dumps(summary,indent=2)+"\n")
