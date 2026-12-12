"""Validate public observations, recompute choices, and score on disjoint batches."""
import csv
import gzip
import json
import random
import subprocess
from collections import Counter
from statistics import mean
from probe import folder,binary,replay


def div(x,n):
    return x//n if x>=0 else -((-x)//n)


def rank(scores):
    # Rust integer arithmetic, including truncation toward zero.
    n = len(scores)
    k = (n+3)//4
    return div(75*div(sum(scores),n)+25*div(sum(sorted(scores)[-k:]),k),100)


def best(values):
    return min(values,key=lambda k:(values[k],k))


def validate(t):
    d = t["draw"]
    assert t["world_width"]==36 and t["plan"]==32 and not t["terminal"]
    assert not t["profile"]["exact"]
    if not d["scores"]:
        assert not any(s[0]=="pimc" for s in t["profile"]["stages"])
        return {}
    assert len(d["queues"])==len(d["holes"])==16
    visible = list(map("IOTSZJL".index,[t["cur"],*t["q"]]))
    for q,h in zip(d["queues"],d["holes"]):
        assert q[:6]==visible and len(q)==len(h)==19
        mask = t["mask"]
        for piece in q[6:]:
            assert 0<=piece<7 and (mask & (1<<piece))
            mask = (mask ^ (1<<piece)) or 127
        prev = (1023^t["rows"][0]).bit_length()-1
        for hole in h:
            assert 0<=hole<10 and hole!=prev
            prev = hole
    values = dict(d["scores"])
    assert len(values)==len(d["scores"]) and all(len(v)==16 for v in values.values())
    assert best({k:rank(v) for k,v in values.items()})==d["chosen"]
    return values


def inspect(i):
    game = list(map(json.loads,replay(i).splitlines()))
    batches = [list(map(json.loads,gzip.open(folder/"raw"/f"{i:02}-{b:02}.gz"))) for b in range(13)]
    for batch in batches:
        assert batch[0]["args"]==game[0]["args"] and batch[0]["probe"]
        assert batch[-1]["status"]=="finish"
        assert [t["turn"] for t in batch[1:-1]]==list(range(0,144,12))
    data = dict(game=game,B=batches[1],C=batches[5])
    actual = subprocess.check_output([binary,"audit"],input=json.dumps(data).encode())
    checks = {r["turn"]:r["agree"][2] for r in map(json.loads,actual.splitlines()) if "agree" in r}
    for j in range(1,13):
        ref = game[1+(j-1)*12]
        turns = [b[j] for b in batches]
        assert turns[0]["proposal"]==ref["path"] and turns[0]["nodes"]==ref["nodes"]
        for t in turns:
            assert all(t[k]==ref[k] for k in ("turn","rows","deadline","cur","hold","q","mask","draws","spawned","path"))
        scores = list(map(validate,turns))
        roots = list(scores[0])
        assert all(list(s)==roots for s in scores)
        if roots:
            assert len({t["draw"]["seed"] for t in turns})==13
            assert len({str((t["draw"]["queues"],t["draw"]["holes"])) for t in turns})==13
        else:
            assert all(t["proposal"]==ref["path"] for t in turns)
        def pool(start,count):
            return {k:rank([v for s in scores[start:start+count] for v in s[k]]) for k in roots}
        holdout = pool(9,4)
        row = dict(index=i,turn=ref["turn"],g=ref["g"],roots=len(roots),physical_change=int(not checks[ref["turn"]]))
        for count in (1,2,4):
            size = 16*count
            choices = []
            for tag,start in (("a",1),("b",5)):
                estimate = pool(start,count)
                choice = best(estimate) if roots else -1
                row[f"{tag}{size}"] = choice
                row[f"value_{tag}{size}"] = holdout.get(choice,0)
                choices.append(choice)
            row[f"change{size}"] = int(choices[0]!=choices[1])
            row[f"gap{size}"] = abs(row[f"value_a{size}"]-row[f"value_b{size}"])
            row[f"cost{size}"] = (row[f"value_a{size}"]+row[f"value_b{size}"])/2
        first = sorted(pool(1,1).values())
        row["margin"] = first[1]-first[0] if len(first)>1 else None
        row["delta"] = row["cost64"]-row["cost16"]
        row["delta32"] = row["cost32"]-row["cost16"]
        row["stability_delta"] = row["change64"]-row["change16"]
        yield row


def summary(rows):
    result = dict(states=len(rows),inactive=sum(not r["roots"] for r in rows),
                  physical_change=sum(r["physical_change"] for r in rows))
    for k in ("change16","change32","change64","stability_delta","delta32","delta"):
        rng = random.Random(81760)
        values = [mean(r[k] for r in rows if r["index"]==i) for i in range(20)]
        boot = sorted(sum(rng.choices(values,k=20))/20 for _ in range(10000))
        result[k] = dict(avg=mean(values),ci=[boot[249],boot[9749]])
    for size in (16,32,64):
        gaps = [r[f"gap{size}"] for r in rows if r[f"change{size}"]]
        result[f"changed{size}"] = dict(count=len(gaps),mean_abs_gap=mean(gaps) if gaps else None)
    result["moves64_vs16"] = Counter("same" if r[f"{tag}64"]==r[f"{tag}16"] else
        "better" if r[f"value_{tag}64"]<r[f"value_{tag}16"] else
        "worse" if r[f"value_{tag}64"]>r[f"value_{tag}16"] else "tie"
        for r in rows for tag in "ab")
    return result


if __name__=="__main__":
    assert len(list((folder/"raw").glob("*.gz")))==260
    rows = [r for i in range(20) for r in inspect(i)]
    with (folder/"states.csv").open("w") as f:
        writer = csv.DictWriter(f,rows[0],lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    result = summary(rows)
    (folder/"results.json").write_text(json.dumps(result,indent=2)+"\n")
    print(result)
