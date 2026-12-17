"""Summarize all paired scores, failures, CPU and proof coverage on the new panel."""
import csv
from collections import Counter
import gzip
import json
from pathlib import Path

out=Path(__file__).resolve().parent
rows=list(csv.DictReader((out/"validation.csv").open()))
summary={}
for mode in ("certify","certify-high"):
    group=[r for r in rows if r["case"].endswith("-"+mode)]
    assert len(group)==8
    pairs=[]
    causes=Counter()
    for r in group:
        i=int(r["index"])
        trace=list(map(json.loads,gzip.open(out/f"validation-{i}-{mode}.jsonl.gz")))
        for step in trace[1:-1]:
            for plan in step.get("plans",[]):
                causes.update(reason for _,_,status,_,reason in plan["queries"] if status=="UNKNOWN")
        pieces=int(r["pieces"])
        base=int(r["baseline"])
        pairs.append(dict(index=i,bc4=base,pieces=pieces,status=r["status"]))
    finished=[p for p in pairs if p["status"]=="finish"]
    summary[mode]=dict(pairs=pairs,completed=len(finished),pieces_completed=sum(p["pieces"] for p in finished),
                       wins=sum(p["pieces"]<p["bc4"] for p in finished),
                       ties=sum(p["pieces"]==p["bc4"] for p in finished),
                       losses=len(pairs)-sum(p["pieces"]<=p["bc4"] for p in finished),
                       certified=sum(int(r["certified"]) for r in group),
                       decisions=sum(int(r["decisions"]) for r in group),
                       cpu_s=sum(float(r["cpu_s"]) for r in group),
                       bc4_total=sum(int(r["baseline"]) for r in group),
                       bc4_cpu_s=sum(float(r["bc4_cpu"]) for r in group),unknown_queries=causes)
(out/"summary.json").write_text(json.dumps(summary,indent=2)+"\n")
