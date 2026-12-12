"""Audit triplets, compute matched statistics and check training retention."""
import csv
import gzip
import hashlib
import json
import random
import subprocess
import sys
from collections import Counter
from statistics import mean, median

from pair_run import folder, model, source_key
from validate import binary, out, seed
from measure import replay, source
from audit import history, seed as old_seed

arms = ("base","v1","v2")


def separation():
    test = {source_key(i,True) for i in range(64)}
    assert len(test)==64
    assert test.isdisjoint(source(i) for i in range(800))
    assert test.isdisjoint(seed(i) for i in range(64))
    for split,n in (("train",300),("dev",12),("final",200)):
        assert test.isdisjoint(str(old_seed(split,i)) for i in range(n))
    for name in ("real_preview/fresh","paired_training/dev","paired_training/final"):
        for p in (out.parent/name).glob("*.gz"):
            with gzip.open(p) as f:
                assert json.loads(next(f))["args"][0] not in test


def load(i,arm):
    key = source_key(i,True)
    data = gzip.decompress((folder/"test"/f"{i:03}-{arm}.gz").read_bytes())
    meta,*turns,end = map(json.loads,data.splitlines())
    assert meta["args"][:5]==[key,"9","0","formal","base" if arm=="base" else "trained"]
    if arm!="base":
        file = model if arm=="v2" else out/"route-v1.txt"
        assert meta["sha256"]==hashlib.sha256(file.read_bytes()).hexdigest()
    assert len(turns)==end["pieces"]
    if end["status"]=="finish":
        assert end["cleared"]==9
        stream, steps = replay(key,turns)
        cost = len(steps)
    else:
        assert end["status"]=="cap"
        subprocess.run([binary,"--replay-cap"],input=data,check=True)
        stream = list(history(turns))[-1]
        cost = 49
    return dict(cost=cost,stream=stream,opening=turns[0]["rows"],
                cpu=meta["cpu_s"],nodes=sum(t["nodes"] for t in turns),
                paths=[t["path"] for t in turns])


def compare(a,b):
    delta = [x["cost"]-y["cost"] for x,y in zip(a,b,strict=True)]
    rng = random.Random(51792)
    boot = sorted(mean(rng.choices(delta,k=len(delta))) for _ in range(10000))
    cpu = [x["cpu"]-y["cpu"] for x,y in zip(a,b)]
    cpu_boot = sorted(mean(rng.choices(cpu,k=len(cpu))) for _ in range(10000))
    return dict(cpu_delta=mean(cpu),cpu_interval=[cpu_boot[249],cpu_boot[9749]],wins=sum(x<0 for x in delta),ties=delta.count(0),losses=sum(x>0 for x in delta),
                same_paths=sum(x["paths"]==y["paths"] for x,y in zip(a,b)),
                difference=mean(delta),interval=[boot[249],boot[9749]],delta=delta)


def main():
    separation()
    assert len(list((folder/"test").glob("*.gz")))==192
    races = {arm:[load(i,arm) for i in range(64)] for arm in arms}
    for group in zip(*races.values()):
        longest = max(r["stream"] for r in group)
        assert all(r["opening"]==group[0]["opening"] and longest.startswith(r["stream"])
                   for r in group)
    report = {}
    for arm,runs in races.items():
        scores = [r["cost"] for r in runs]
        report[arm] = dict(total=sum(scores),mean=mean(scores),median=median(scores),
                           failures=scores.count(49),distribution=dict(sorted(Counter(scores).items())),
                           cpu_s=sum(r["cpu"] for r in runs),nodes=sum(r["nodes"] for r in runs))
    for a,b in (("v2","base"),("v2","v1"),("v1","base")):
        report[a+"_vs_"+b] = compare(races[a],races[b])
    (folder/"evaluation.json").write_text(json.dumps(report,indent=2)+"\n")
    for name,summary in report.items():
        print(name,{k:v for k,v in summary.items() if k!="delta"})
    with (folder/"scores.csv").open("w") as f:
        writer = csv.writer(f,lineterminator="\n")
        writer.writerow(["index",*arms])
        writer.writerows([i,*(races[a][i]["cost"] for a in arms)] for i in range(64))


if __name__=="__main__":
    main()
