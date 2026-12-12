"""Exploratory compute allocation. Threshold uses only first-batch margins."""
import csv
import gzip
import json
from statistics import mean,quantiles
from score import rank,folder

rows = list(csv.DictReader((folder/"states.csv").open()))
cut = quantiles([int(r["margin"]) for r in rows if r["margin"]],n=4)[0]
records = []
for i in range(20):
    for tag,b in (("a",1),("b",5)):
        games = list(map(json.loads,gzip.open(folder/"raw"/f"{i:02}-{b:02}.gz")))[1:-1]
        for t,r in zip(games,rows[i*12:i*12+12],strict=True):
            assert int(r["turn"])==t["turn"] and int(r["index"])==i
            values = sorted(rank(v) for _,v in t["draw"]["scores"])
            if len(values)<2:
                continue
            gap = values[1]-values[0]
            if tag=="a":
                assert gap==int(r["margin"])
            delta = int(r[f"value_{tag}64"])-int(r[f"value_{tag}16"])
            records.append((gap,r[f"{tag}64"]!=r[f"{tag}16"],delta))
report = dict(cut=cut)
for name,subset in (("close",[r for r in records if r[0]<=cut]),("other",[r for r in records if r[0]>cut])):
    report[name] = dict(n=len(subset),changed=sum(r[1] for r in subset),better=sum(r[2]<0 for r in subset),
                        worse=sum(r[2]>0 for r in subset),sum_delta=sum(r[2] for r in subset),
                        mean_delta=mean(r[2] for r in subset))
report["relative_worlds"] = (len(records)+3*report["close"]["n"])/len(records)
(folder/"margin.json").write_text(json.dumps(report,indent=2)+"\n")
print(report)
